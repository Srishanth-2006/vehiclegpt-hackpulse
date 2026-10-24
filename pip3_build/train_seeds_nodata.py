"""Seeds for the new 'no_data' class: questions about things this car's log does not record (the log has 14 sensors: speed,
charge level, battery temperature and current, heater power, outside temperature, tire pressure, 12 V voltage, cell imbalance,
coolant flow, regen power, battery health, odometer, estimated range) plus fault codes and driver-assist events.
Concepts: the six no-data concepts the system already declares in lexicon.yaml (charging, location, fuel, tire wear, brakes,
cabin temperature) plus other things a driver might expect but the log lacks (door/window state, software, warranty, repair cost). Themes that mirror
the 100 pasted test questions (service history, idling, harsh driving, parking sensors, charging advice) are deliberately NOT included, so
those test items stay a clean check of whether the class generalises. Written 2026-10-17 by the assistant. NOTE: some themes overlap the
categories of the 100 pasted questions; near-duplicates of any test question are removed automatically by build_train2.py."""

NODATA = {
 "charging": [
  "how long did my last charge take", "what did I spend on charging this month", "how fast does the car charge at a fast charger",
  "show me my charging sessions", "how many kWh did I add last time I plugged in", "what's the charging power right now"],
 "location": [
  "where did I park yesterday", "show me the route I took to work", "what are my GPS coordinates", "where am I right now",
  "list the places I drove this week", "which roads did I use on my last trip"],
 "fuel": [
  "how much fuel is left", "what is my petrol consumption", "when do I need to refill the tank", "what's my diesel economy",
  "how many litres per hundred do I use", "is the fuel level low"],
 "tire_wear": [
  "how worn are my tires", "what's the tread depth", "do my tyres need replacing because of wear", "how much tread is left",
  "are the tires wearing unevenly", "when will I need new tyres"],
 "brakes": [
  "how worn are the brake pads", "is the brake fluid low", "are my brakes in good shape", "do the brakes need servicing",
  "what's the brake pad thickness", "is anything wrong with the braking system"],
 "cabin": [
  "what is the temperature inside the cabin", "how warm is it in the car", "how fast does the cabin cool down",
  "why is the cabin slow to heat up", "is the air conditioning working well", "how cold is it inside"],
 "body": [
  "are all the doors closed", "is the window open", "did I leave the boot unlocked", "what's the state of the seat heating",
  "is the sunroof shut", "which seatbelts are fastened"],
 "software": [
  "is there a software update", "what firmware version is the car on", "when was the last update installed",
  "does the infotainment need updating", "is my map data current", "what version of the app am I using"],
 "money": [
  "is the warranty still valid", "how much will the repair cost", "what does my insurance cover", "how much did the car cost to run this year",
  "what's the resale value", "what are the service fees"],
}
