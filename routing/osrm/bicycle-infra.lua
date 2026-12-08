-- Strict tier search is selected by the API's nested exclusions, then stress metres.
local upstream = dofile('/opt/bicycle.lua')
local original_setup, original_way = upstream.setup, upstream.process_way
local classes={'enhanced','boulevard','paintedlow','paintedhigh','signed','ordinary'}
upstream.setup=function()
 local p=original_setup()
 p.properties.use_turn_restrictions=true
 p.properties.weight_name='tucson_stress'
 p.properties.weight_precision=1
 p.classes=Sequence(classes)
 local sets={}
 for first=1,#classes do
  local list={}
  for i=first,#classes do list[#list+1]=classes[i] end
  sets[#sets+1]=Set(list)
 end
 p.excludable=Sequence(sets)
 return p
end
upstream.process_way=function(profile,way,result,relations)
 original_way(profile,way,result,relations)
 if way:get_value_by_key('oneway:bicycle')=='yes' then result.backward_mode=mode.inaccessible end
 local rank=tonumber(way:get_value_by_key('tucson:tier'))
 local multiplier=tonumber(way:get_value_by_key('tucson:factor'))
 if not rank or not multiplier then result.forward_mode=mode.inaccessible;result.backward_mode=mode.inaccessible;return end
 if rank>0 then
  result.forward_classes[classes[rank]]=true
  result.backward_classes[classes[rank]]=true
 end
 if result.forward_mode~=mode.inaccessible then result.forward_rate=1/multiplier end
 if result.backward_mode~=mode.inaccessible then result.backward_rate=1/multiplier end
end
upstream.process_turn=function(profile,turn)
 turn.duration=0
 turn.weight=turn.is_u_turn and 2500 or 0
end
return upstream
