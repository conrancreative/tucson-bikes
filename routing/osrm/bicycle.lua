-- Upstream OSRM v6.0.0 bicycle costs; retain the prepared graph's safety guards.
local upstream = dofile('/opt/bicycle.lua')
local upstream_setup = upstream.setup
local upstream_way = upstream.process_way
upstream.setup = function()
  local profile = upstream_setup()
  profile.properties.use_turn_restrictions = true
  return profile
end
upstream.process_way = function(profile, way, result, relations)
  upstream_way(profile, way, result, relations)
  -- The upstream profile may allow walking backwards along a one-way road.
  -- This baseline compares bicycle routes on the already validated directed graph.
  if way:get_value_by_key('oneway:bicycle') == 'yes' then
    result.backward_mode = mode.inaccessible
  end
end
return upstream
