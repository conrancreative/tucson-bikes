import unittest
from export_osrm_network import curated_tags, restriction_members, unique_via_path

class OSRMExportTests(unittest.TestCase):
    def edge(self,**changes):
        return {'id':'a','highway':'residential','name':'Example','category':'bike_boulevard','source':'pag','speed_mph':None,'lanes':None,**changes}

    def test_agency_evidence_does_not_become_an_invented_physical_path(self):
        raw={'highway':'residential','bicycle':'no','cycleway:left':'opposite_lane','oneway':'-1','bicycle:backward':'yes'}
        tags=curated_tags(raw,self.edge(),False)
        self.assertEqual(tags['highway'],'residential')
        self.assertEqual(tags['bicycle'],'yes')
        self.assertEqual(tags['oneway:bicycle'],'yes')
        self.assertEqual(tags['cycleway'],'shared_lane')
        self.assertNotIn('cycleway:left',tags)
        self.assertNotIn('bicycle:backward',tags)
        self.assertEqual(raw['bicycle'],'no')

    def test_reviewed_protected_lane_replaces_stale_lane_tags(self):
        tags=curated_tags({'surface':'asphalt','cycleway:right':'lane'},self.edge(category='separated_bike_lane',source='project_override'),True)
        self.assertEqual(tags['cycleway'],'track')
        self.assertNotIn('cycleway:right',tags)
        self.assertEqual(tags['surface'],'asphalt')
        self.assertEqual(tags['oneway'],'no')

    def test_pag_facilities_export_as_rideable_over_osm_dismount(self):
        from validate_routing_network import edge_status

        for highway, facility, category, permission in (
            ('footway', 'Shared-Use Path', 'shared_use_path', 'designated'),
            ('residential', 'Bike Lane', 'bike_lane', 'yes'),
        ):
            with self.subTest(facility=facility):
                raw={'highway':highway,'bicycle':'dismount'}
                self.assertEqual(edge_status(raw,[{'facility_type':facility}])[0],'supported')
                tags=curated_tags(raw,self.edge(highway=highway,category=category),True)
                self.assertEqual(tags['bicycle'],permission)
                self.assertEqual(raw['bicycle'],'dismount')

    def test_node_turn_and_ordered_via_chain_preserved(self):
        edges=[{'id':str(i),'way_id':w,'from':a,'to':b} for i,w,a,b in [(0,10,1,2),(1,20,2,3),(2,20,3,4),(3,30,4,5)]]
        graph={'edges':edges,'forbidden':[(0,1)],'via_rules':[{'id':99,'rule':'no_straight_on','from_way':10,'via_ways':[20],'to_way':30,'junctions':[2,4]}]}
        result=list(restriction_members(graph,{str(i):i+100 for i in range(4)}))
        self.assertEqual(result[0][0],[('w',100,'from'),('n',2,'via'),('w',101,'to')])
        self.assertEqual(result[1][0],[('w',100,'from'),('w',101,'via'),('w',102,'via'),('w',103,'to')])

    def test_impossible_chain_is_documented_not_silently_routed(self):
        graph={'edges':[],'forbidden':[],'via_rules':[{'id':99,'rule':'no_straight_on','from_way':10,'via_ways':[20],'to_way':30,'junctions':[2,4]}]}
        inactive=[]
        self.assertEqual(list(restriction_members(graph,{},inactive)),[])
        self.assertEqual(inactive[0]['id'],99)
        edges=[{'way_id':1,'from':a,'to':b} for a,b in [(1,2),(2,4),(1,3),(3,4)]]
        with self.assertRaises(ValueError):unique_via_path(edges,1,1,4)
