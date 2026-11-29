# Bicycle journey-time research

Reviewed November 23, 2026. Research findings and proposed design, not implemented
ETA weights. The approved 9 mph setting remains unchanged.

## Measured cycling speeds

- A Zurich GPS study of 351 cyclists reports mean trip speeds of 17.62 km/h
  (10.95 mph) for conventional bicycles, 18.55 km/h (11.53 mph) for e-bikes and
  23.24 km/h (14.44 mph) for speed pedelecs. Gradients, rider characteristics,
  bicycle type and infrastructure influence observed speed. These are study
  results, not representative Tucson defaults.
  [Maurer et al., 2025, figures 3 and 6](https://www.research-collection.ethz.ch/server/api/core/bitstreams/9f5cd3b3-9fa7-4652-97e9-be8832845282/content)
- Swedish field observations on pedestrian/cycle paths report site average
  speeds of 15–25 km/h (9.3–15.5 mph). Slower sites included uphill sections,
  intersections and higher pedestrian flows. Site speeds are not door-to-door
  trip averages.
  [Eriksson et al., 2018](https://vti.diva-portal.org/smash/get/diva2%3A1261449/FULLTEXT01.pdf)
- A Belgian GPS-based signal-delay study reports average cycling speed of
  17.8 km/h (11.1 mph) over its selected locations/directions. Its sampling
  deliberately focused on problematic signalized intersections, not a random
  sample of all urban riding.
  [Measuring Delays for Bicycles, 2020](https://www.mdpi.com/2220-9964/9/3/174)

Inference: 9 mph is a conservative starting riding-speed assumption relative to
these samples, not an established Tucson average. Keep moving speed separate
from elapsed journey speed so signal delays are not counted twice.

## Signal probability and expected wait

For a simplified fixed cycle with uniform random arrivals, one usable green
window, cycle C, usable green G and red/non-start window R=C-G:

```text
P(stop) = R / C
E(wait | stopped) = R / 2
E(wait per arrival) = R² / (2C)
```

Example, not Tucson timing: C=90 s, G=30 s gives a 2/3 stop probability,
30 s mean wait conditional on stopping, and 20 s average over all arrivals.
Use the phase available to the actual bicycle movement, not an unrelated car
green. This is not a current-phase forecast. Coordination, actuation, demand,
queues and upstream stops can violate uniform/random arrival assumptions.
Do not use permissive late pedestrian departures as a routing instruction.

[Bicycle delay study, section 4.2](https://www.mdpi.com/2220-9964/9/3/174)
[FHWA informational guide, section 7.1.6](https://www.fhwa.dot.gov/publications/research/safety/04091/07.cfm)

## Push buttons and HAWKs

No defensible universal button-to-crossing wait was found. Distinguish request
registration/hold, warning/clearance sequence, crossing movement, and restarting.

FHWA's 2016 study, using Tucson observations from February 2015, reports
3–4 s flashing yellow, 3–4 s steady yellow, and 1 s vehicle-red-to-WALK clearance
at the studied Tucson sites. Arithmetic implies approximately 7–9 s from the
start of that sequence to WALK, not a current citywide button-to-WALK average.
Hot-button operation starts the sequence after a press; coordination or prior
activation can add a hold. It must not be confused with the WALK duration or
the full pedestrian clearance interval.
[FHWA PHB evaluation, chapter 6](https://www.fhwa.dot.gov/publications/research/safety/16040/006.cfm)

Tucson describes separate HAWK/BikeHAWK, TOUCAN and PELICAN systems. PELICAN
crossings can require two requests/stages separated by a median; TOUCAN has
dedicated bicycle and pedestrian movements. Model each actual traversed stage,
not a single generic delay for every push-button record.
[City crossing guide](https://www.tucsonaz.gov/Departments/Transportation-Mobility/Bicycle-Pedestrian-Program/Bicycle-Pedestrian-Push-Button-Crossings)

Tucson also describes downtown pre-timed plans varying by time of day, and
traffic-actuated signals controlled by demand. RTOC manages the city system.
The reviewed pages did not provide a current, comprehensive public feed of
per-movement cycle/phase timings or button-response observations.
[City signal operation](https://www.tucsonaz.gov/Departments/Transportation-Mobility/Traffic-Engineering-Division/Traffic-Signal-Operation?lang_update=639161420783657130)

## What Google publicly explains

For driving, Google documents combining live aggregate traffic observations
with historical patterns to predict conditions when a traveler will reach each
road section. Its published DeepMind collaboration describes connected groups
of road segments and learned travel-time predictions used to rank routes.
These publications describe driving traffic prediction, not a complete bicycle
ETA specification or a guaranteed description of every current implementation.
[Google Maps 101](https://blog.google/products-and-platforms/products/maps/google-maps-101-how-ai-helps-predict-traffic-and-determine-routes/)
[Google DeepMind](https://deepmind.google/blog/traffic-prediction-with-advanced-graph-neural-networks/)

For bicycle modeling, Google's Isochrones API documentation explicitly describes
speeds adjusted by road type and slope. This API is distinct from the consumer
Maps app. Google also describes cycling route information covering elevation,
traffic, stairs and road types. Those displays do not establish the precise
coefficient or ETA treatment of each factor. The reviewed sources do not
disclose a complete consumer cycling formula, HAWK delay model or personalized
cycling-speed rule.
[Google bicycle-mode documentation](https://developers.google.com/maps/documentation/isochrones/faq)
[Google cycling route information](https://blog.google/products-and-platforms/products/maps/three-new-maps-updates-to-help-plan-your-next-adventure/)

## Proposed Tucson Bikes approach

1. Keep two outputs: physical journey time and route preference/stress score.
   Equal controlled-crossing preference need not mean identical waiting times.
2. Begin with moving time at 9 mph, then separately model expected signal wait,
   stop/restart losses and extra time for any walking or staged crossings.
   Do not add the crossing's riding distance twice. Grade/surface adjustments
   can follow when data are validated.
3. Store timing evidence per crossing movement, direction and time period:
   control type, cycle/usable phase when known, mean/median wait, observation
   count, date, source, uncertainty and whether timings are assumed or measured.
4. Use distributions or scenarios for uncertain timings. Do not describe an
   invented default range as a statistically calibrated confidence interval.
   Correlated/coordinated signals matter when aggregating uncertainty.
5. Pilot measurements on known routes: conventional signal, HAWK/BikeHAWK,
   TOUCAN and staged crossing. Record arrival, button press, usable indication
   and departure separately, by direction and peak/off-peak period. Ten to twenty
   observations per chosen movement/time bucket is a practical pilot target,
   not a guarantee of adequate statistical precision.
6. Compare full predicted journey times with voluntarily supplied ride results.
   Fit simple local parameters first; assess held-out trips before any learned
   model. Request current timing plans or controller data from RTOC if needed;
   no outreach has been sent.

For the 5.71-mile Hop Shop example, riding time at 9 mph is 38 min 4 s. Its seven
matched controlled junctions do not imply seven stops or equal delays. Actual
total ETA remains uncalibrated until movements and timing assumptions are
assigned. A stress score in equivalent minutes must never be displayed as ETA.
