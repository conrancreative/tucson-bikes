"""Approved infrastructure-first OSRM policy. Duration never ranks alternatives."""
import math

TIERS=('protected','enhanced','boulevard','painted_low','painted_high','signed','ordinary')
CLASS_NAMES=('enhanced','boulevard','painted_low','painted_high','signed','ordinary')

def tier(edge):
    category=edge['category']
    if category in ('shared_use_path','separated_bike_lane'):return 0
    if category=='enhanced_bike_route':return 1
    if category=='bike_boulevard':return 2
    if category=='bike_lane':return 3 if edge.get('speed_mph') is not None and edge['speed_mph']<35 else 4
    if category=='signed_bike_route':return 5
    return 6

def factor(edge):
    if edge['category']=='bike_lane':return 1.35 if tier(edge)==3 else 1.5
    return {'shared_use_path':1,'separated_bike_lane':1,'enhanced_bike_route':1.1,'bike_boulevard':1.25,'signed_bike_route':1.5}.get(edge['category'],edge.get('factor',2.2))

def left_turn(a,b,nodes):
    if a['way_id']==b['way_id'] or a.get('name')==b.get('name'):return False
    if b.get('highway') in ('cycleway','path','footway','pedestrian'):return False
    start=nodes[a['from']]['metric'];center=nodes[a['to']]['metric'];end=nodes[b['to']]['metric']
    u=[center[i]-start[i] for i in (0,1)];v=[end[i]-center[i] for i in (0,1)]
    mag=math.hypot(*u)*math.hypot(*v)
    if not mag:return False
    angle=math.degrees(math.acos(max(-1,min(1,sum(x*y for x,y in zip(u,v))/mag))))
    return u[0]*v[1]-u[1]*v[0]>0 and 20<angle<170

def left_turn_blocked(a,b,nodes):
    return left_turn(a,b,nodes) and b.get('speed_mph') is not None and b['speed_mph']>35

def exclusions(max_tier):
    return ','.join(name.replace('_','') for name in TIERS[max_tier+1:])
