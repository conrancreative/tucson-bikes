-- Explicit stated preferences use existing private event storage and retention.
begin;
alter table product_events drop constraint if exists product_events_event_name_check;
alter table product_events add constraint product_events_event_name_check check(event_name in ('page_view','route_requested','map_point_selected','trip_swapped','trip_cleared','infrastructure_mix_opened','map_layers_opened','route_panel_changed','route_result','route_option_selected','route_preference_submitted','route_reaction_submitted','score_opened','feedback_opened','feedback_submitted','layer_changed'));
commit;
