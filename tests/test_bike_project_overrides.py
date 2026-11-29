import copy
import json
import unittest
from pathlib import Path

from bike_project_overrides import apply_map_overrides,inherit_roundabout_facilities,project_crossing_controls
from shapely.geometry import Point
from import_bike_project_overrides import normalize_row,match_segment,street_matches
from local_router import classify_edge


class ProjectOverrideTests(unittest.TestCase):
    def row(self,**changes):
        row={'road_name':'N Example Blvd','start_cross_street':'First St','end_cross_street':'Third St',
             'infrastructure_type':'bike lane painted','side_or_direction':'both directions','status':'completed',
             'date_observed_or_completed':'2026/11/24','speed_limit_mph':'30','vehicle_lane_count':'2'}
        return {**row,**changes}

    def test_completed_rows_normalize_and_keep_identity_when_reordered(self):
        a=normalize_row(self.row(),'https://example.com/sheet',2)
        b=normalize_row(self.row(speed_limit_mph='25'),'https://example.com/sheet',8)
        self.assertEqual(a['project_id'],b['project_id'])
        self.assertEqual(a['facility_type'],'Bike Lane')
        self.assertEqual(a['speed_mph'],30)
        self.assertIsNone(normalize_row(self.row(status='planned'),'x',2))
        for changes in ({'speed_limit_mph':'0'},{'vehicle_lane_count':'2.5'},
                        {'exceptions':'no lane near school'},{'side_or_direction':'northbound'}):
            with self.subTest(changes=changes),self.assertRaises(ValueError):
                normalize_row(self.row(**changes),'x',2)

    def test_project_precedes_pag_and_osm_and_blank_fields_fall_back(self):
        model=json.loads((Path(__file__).resolve().parents[1]/'config/routing_model.json').read_text())
        edge={'tags':{'highway':'tertiary','cycleway':'track','maxspeed':'40','lanes':'5'},
              'agency_matches':[{'objectid':1,'facility_type':'Bike Route'}],
              'road_context':{'speed_mph':35,'lanes':4},
              'project_override':{'id':'project','facility_type':'Bike Lane','speed_mph':30,'lanes':2}}
        result=classify_edge(edge,model)
        self.assertEqual((result['source'],result['category'],result['speed_mph'],result['lanes'],result['factor']),
                         ('project_override','bike_lane',30,2,1.35))
        edge['project_override']['speed_mph']=None
        self.assertEqual(classify_edge(edge,model)['speed_mph'],35)
        del edge['project_override']
        self.assertEqual(classify_edge(edge,model)['source'],'pag')

    def test_names_do_not_confuse_avenue_and_street(self):
        self.assertTrue(street_matches('6Th Ave','North 6th Avenue'))
        self.assertTrue(street_matches('Speedway','East Speedway Boulevard'))
        self.assertFalse(street_matches('6th Avenue','East 6th Street'))

    def test_matching_follows_connected_road_and_short_junction_not_parallel_road(self):
        def way(i,name,ns,coords,**tags):
            return {'id':i,'nodes':ns,'coordinates':coords,'tags':{'name':name,'highway':'residential',**tags}}
        ways=[way(1,'North Example Boulevard',[1,2],[[-110,32],[-110,32.001]]),
              way(2,'North Example Boulevard',[3,4],[[-110,32.0011],[-110,32.002]]),
              way(3,'East First Street',[10,1],[[-110.001,32],[-110,32]]),
              way(4,'East Third Street',[4,11],[[-110,32.002],[-110.001,32.002]]),
              way(5,'Cross Road',[2,3,12],[[-110,32.001],[-110,32.0011],[-110.001,32.0011]]),
              way(6,'Other Road',[10,11],[[-110.001,32],[-110.001,32.002]])]
        record=normalize_row(self.row(),'x',2)
        keys,geometry=match_segment(record,ways)
        self.assertEqual({k[0] for k in keys},{1,2,5})
        self.assertNotIn((5,3,12),keys)
        self.assertEqual(geometry['type'],'MultiLineString')
        with self.assertRaises(ValueError):match_segment(record,[w for w in ways if w['id']!=5])

    def test_map_precedence_clips_same_road_only_and_preserves_other_roads(self):
        feature=lambda name,y:{'type':'Feature','geometry':{'type':'LineString','coordinates':[[0,y],[3,y]]},
                                'properties':{'street':name,'facility_type':'Bike Route','source':'pag','bikeway_ids':['old']}}
        other=feature('Other Road',0)
        data={'routes':{'features':[feature('N Example Blvd',0),other]}}
        project={'type':'Feature','id':'project:1','geometry':{'type':'MultiLineString','coordinates':[[[1,0],[2,0]]]},
                 '_current':True,'_mask':{'type':'Polygon','coordinates':[[[1,-1],[2,-1],[2,1],[1,1],[1,-1]]]},
                 'properties':{'street':'Example Boulevard','source':'project_override','facility_type':'Bike Lane',
                               'bikeway_ids':['project:1'],'length_miles':1}}
        original_other=copy.deepcopy(other)
        result=apply_map_overrides(data,[project])
        self.assertEqual(other,original_other)
        self.assertEqual(result['routes']['features'][0]['geometry']['type'],'MultiLineString')
        self.assertEqual(result['routes']['features'][-1]['properties']['facility_type'],'Bike Lane')
        self.assertIn('old',result['routes']['features'][-1]['properties']['bikeway_ids'])

    def test_roundabout_inherits_opposing_bike_arms_but_not_single_or_adjacent_arm(self):
        nodes={1:{'metric':(-10,0)},2:{'metric':(0,10)},3:{'metric':(10,0)},4:{'metric':(0,-10)},
               5:{'metric':(-30,0)},6:{'metric':(30,0)},7:{'metric':(0,30)}}
        def edge(i,a,b,way,tags,matches=()):
            return {'id':str(i),'from':a,'to':b,'way_id':way,'tags':tags,'status':'supported' if matches else 'blocked',
                    'direction_resolved':True,'agency_matches':list(matches)}
        circle=[edge(i,a,b,1,{'highway':'tertiary','junction':'roundabout','oneway':'yes','cycleway:both':'no'})
                for i,(a,b) in enumerate([(1,2),(2,3),(3,4),(4,1)])]
        match=[{'objectid':1,'facility_type':'Bike Lane'}]
        left=edge(10,5,1,2,{'name':'Example Boulevard','highway':'tertiary'},match)
        right=edge(11,3,6,3,{'name':'Example Boulevard','highway':'tertiary'},match)
        adjacent=edge(12,2,7,4,{'name':'Example Boulevard','highway':'tertiary'},match)
        for arms,expected in [([left],False),([left,adjacent],False),([left,right],True)]:
            edges=copy.deepcopy(circle+arms)
            inherit_roundabout_facilities(edges,nodes,{})
            self.assertEqual(all(e.get('junction_inheritance') for e in edges[:4]),expected)
            self.assertTrue(all(e['tags']['oneway']=='yes' for e in edges[:4]))
        edges=copy.deepcopy(circle+[left,right])
        inherit_roundabout_facilities(edges,nodes,{1:{'barrier':'gate','access':'private'}})
        self.assertEqual(edges[0]['status'],'blocked')

    def test_signal_credit_requires_agency_evidence_and_exact_project_junction(self):
        nodes={1:{'metric':(0,-30)},2:{'metric':(0,0)},3:{'metric':(10,0)},4:{'metric':(10,30)},5:{'metric':(40,0)}}
        def edge(i,a,b,junction=False,project='p'):
            return {'id':str(i),'from':a,'to':b,'way_id':i,'meters':30 if not junction else 10,
                    'status':'supported','tags':{'name':'Cross Road' if junction else 'Example Boulevard'},
                    'project_override':{'id':project,'road_name':'Example Blvd','is_junction':junction}}
        edges=[edge(1,1,2),edge(2,2,3,True),edge(3,3,4),edge(4,3,5,project='other')]
        control={'id':'Traffic Signal:1','layer':'Traffic Signal','metric':Point(5,0),
                 'properties':{'Street':'Cross Rd','Intersecti':'Example Blvd'},
                 'public':{'id':'Traffic Signal:1'}}
        matches,movements,reviews=project_crossing_controls([control],edges,nodes,{('2','3')},[],[],[{'id':control['id']}])
        self.assertEqual(len(matches),1)
        self.assertEqual([(m['from_edge'],m['to_edge']) for m in movements],[('1','2')])
        self.assertEqual(reviews,[])
        control['properties']['Intersecti']='Unrelated Avenue'
        self.assertEqual(project_crossing_controls([control],edges,nodes,set(),[],[],[])[1],[])
        self.assertEqual(project_crossing_controls([],edges,nodes,set(),[],[],[])[1],[])


if __name__=='__main__':unittest.main()
