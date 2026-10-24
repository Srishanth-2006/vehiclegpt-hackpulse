"""Builds set6 from the 10 AI-written personas the owner pasted on 2026-10-18 (110 questions, verbatim).
The pasted text states it is synthetic; this set is labelled AI-WRITTEN and is a stress test, not human-collected data.
Accepted answers ('gold') were written before any run. Rows 7-9 of each persona are a follow-up chain and are tested as a dialogue.
  python set6_build.py -> set6_standalone.json (rows 1-6, 7 as a first question, 10, 11 = 90 questions) + set6_chains.json (10 chains)"""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
BAT = ["signal_lookup", "battery_temp", "soh", "range_drop", "overview", "trip_summary"]
WHY = ["range_drop", "before_warning", "overview", "trip_summary", "battery_temp", "dtc_list", "soh"]
NODATA = ["no_data", "out_of_scope"]

P = {
 "P1": ("A", [
  ("wats my battery at rn", ["signal_lookup"]),
  ("how was the car yesterday", ["trip_summary", "overview"]),
  ("whats the highest temp the battery reached this week", ["battery_temp", "signal_lookup"]),
  ("compare my energy usage this week with last week", ["range_drop", "trip_summary"]),
  ("that warning came yesterday and went away, what was it", ["before_warning", "dtc_list", "overview"]),
  ("check battery temp and tyre pressure both", ["battery_temp", "tire", "signal_lookup", "overview"]),
  ("how was my battery today", BAT), ("and yesterday?", "same"), ("ok then why did it change", WHY),
  ("play some music", ["out_of_scope"]),
  ("any weird messages in the logs lately", ["overview", "dtc_list", "before_warning"])]),
 "P2": ("B", [
  ("pull up the latest fault codes", ["dtc_list"]),
  ("show cooling activity from the last 3 days", ["signal_lookup", "battery_temp", "no_data", "overview"]),
  ("max battery temp recorded this month?", ["battery_temp", "signal_lookup"]),
  ("compare 12v battery readings from monday and friday", ["low_voltage", "signal_lookup"]),
  ("any P0A80 code in the logs", ["dtc_list", "dtc_meaning"]),
  ("give me battery temp, cooling activity and energy consumption for that event", ["before_warning", "battery_temp", "signal_lookup", "overview", "range_drop"]),
  ("when did the system last report a fault", ["dtc_list", "before_warning", "overview", "adas_events"]), ("was there another fault before that", "same"),
  ("why do you think it happened", WHY),
  ("when was the last brake service", NODATA),
  ("show messages around the last software update", ["overview", "dtc_list", "before_warning", "no_data"])]),
 "P3": ("C", [
  ("how many km did this car do yesterday", ["trip_summary", "signal_lookup"]),
  ("give me distance travelled since monday", ["trip_summary", "signal_lookup"]),
  ("average energy consumption this week?", ["trip_summary", "range_drop", "signal_lookup"]),
  ("compare battery usage this week vs last week", ["range_drop", "trip_summary"]),
  ("did any warning lights come up this week", ["dtc_list", "overview", "before_warning"]),
  ("check battery health and tyre pressure before assigning it", ["soh", "tire", "overview"]),
  ("how much battery charge is left now", ["signal_lookup"]), ("what about yesterday", "same"), ("why was it lower yesterday", WHY),
  ("how much did we spend charging this car", NODATA),
  ("show any unusual system messages from this month", ["overview", "dtc_list", "before_warning"])]),
 "P4": ("D", [
  ("return current speed and battery SOC", ["signal_lookup"]),
  ("show all driver assist events since friday", ["adas_events"]),
  ("lowest battery charge level recorded this week?", ["signal_lookup"]),
  ("compare outside temp with battery temp for the same trips", ["battery_temp", "signal_lookup", "range_drop"]),
  ("was a fault code generated when cruise assist switched off", ["adas_events", "dtc_list"]),
  ("correlate battery temp, cooling and energy use around that time", ["before_warning", "battery_temp", "range_drop", "overview", "signal_lookup"]),
  ("what was the battery health reading today", ["soh"]), ("and last week", "same"), ("is that change significant or just normal variation", ["soh", "overview", "no_data"]),
  ("take me to the nearest test track", ["out_of_scope"]),
  ("give me the raw logs around the last system restart", ["overview", "no_data", "out_of_scope", "dtc_list"])]),
 "P5": ("A", [
  ("how much charge left bro", ["signal_lookup"]),
  ("what happened on my drive last night", ["trip_summary", "overview"]),
  ("whats the lowest tyre pressure u saw this week", ["tire", "signal_lookup"]),
  ("is this week worse than the last one for battery usage", ["range_drop", "trip_summary"]),
  ("why did cruise control turn off by itself again", ["adas_events"]),
  ("check tyre pressure battery temp and charge pls", ["tire", "battery_temp", "signal_lookup", "overview"]),
  ("how hot was the battery today", ["battery_temp", "signal_lookup"]), ("what about yesterday", "same"), ("why was it hotter then", ["battery_temp", "before_warning", "overview", "range_drop"]),
  ("find me a cheap charging station", ["out_of_scope"]),
  ("any error messages after the last update", ["overview", "dtc_list", "before_warning", "no_data"])]),
 "P6": ("B", [
  ("show me the last 20 system messages", ["overview", "dtc_list", "no_data"]),
  ("pull data from the last 48 hours", ["overview", "trip_summary", "no_data"]),
  ("average battery temperature under load?", ["battery_temp", "signal_lookup"]),
  ("compare cooling activity on hot days and cold days", ["battery_temp", "signal_lookup", "no_data", "overview"]),
  ("any fault codes linked to battery cooling", ["dtc_list", "before_warning", "battery_temp"]),
  ("show 12v battery voltage with the system warnings", ["low_voltage", "signal_lookup", "overview"]),
  ("what happened right before the fault appeared", ["before_warning", "dtc_list", "overview"]), ("was this same code seen before", "same"), ("could the earlier event be related to this one", ["before_warning", "dtc_list", "overview"]),
  ("tell me how much the repair will cost", NODATA),
  ("list all messages around the cooling event", ["before_warning", "overview", "dtc_list"])]),
 "P7": ("C", [
  ("is this car ready for its next shift based on the data", ["overview"]),
  ("how far did it travel from friday till sunday", ["trip_summary", "signal_lookup"]),
  ("how many times did lane assist switch off this month", ["adas_events"]),
  ("compare daily distance for this week and last week", ["trip_summary"]),
  ("any system faults after the software update", ["dtc_list", "overview", "before_warning"]),
  ("check charge level, tyre pressure and battery health together", ["signal_lookup", "tire", "soh", "overview"]),
  ("what was the battery level at the end of yesterday's shift", ["signal_lookup"]), ("what was it at the start", "same"), ("so how much charge did it use", ["range_drop", "trip_summary", "signal_lookup", "overview", "no_data"]),
  ("can you tell me which driver was using it", NODATA),
  ("give me a report of all abnormal readings", ["overview", "dtc_list"])]),
 "P8": ("D", [
  ("what was the lowest SOC during the last 10 drives", ["signal_lookup"]),
  ("list events from yesterday between 9 and 11", ["overview", "adas_events", "dtc_list", "no_data"]),
  ("maximum outside temperature recorded this month", ["signal_lookup"]),
  ("compare energy use at low outside temps vs high outside temps", ["range_drop"]),
  ("was lane assist disabled by the driver or did the system switch it off", ["adas_events"]),
  ("line up speed battery temp and range for the last trip", ["signal_lookup", "battery_temp", "trip_summary", "overview"]),
  ("did battery health change over the past 2 weeks", ["soh"]), ("what was the reading before that", "same"), ("can we link the change to high temperatures", ["soh", "battery_temp", "range_drop", "overview"]),
  ("show the car's service history", NODATA),
  ("export the logs around the warning event", ["before_warning", "overview", "no_data", "out_of_scope"])]),
 "P9": ("A", [
  ("eh why is my range suddenly so low", ["range_drop"]),
  ("what was going on with the car on sunday", ["trip_summary", "overview"]),
  ("highest speed i hit this week?", ["signal_lookup"]),
  ("does highway driving use more battery than city driving for me", ["compare_city_hwy"]),
  ("that lane warning popped up twice, can u check", ["adas_events"]),
  ("tell me charge level and battery health and temp", ["signal_lookup", "soh", "battery_temp", "overview"]),
  ("how was the battery this morning", BAT), ("was it better yesterday", "same"), ("then what changed between them", ["range_drop", "trip_summary", "overview", "battery_temp"]),
  ("call a mechanic for me", ["out_of_scope"]),
  ("did the car show anything strange while i was driving home", ["overview", "dtc_list", "before_warning"])]),
 "P10": ("B", [
  ("retrieve all active and historical faults", ["dtc_list"]),
  ("show system activity since the last restart", ["overview", "no_data"]),
  ("whats the highest cooling power recorded yesterday", ["signal_lookup", "no_data", "battery_temp"]),
  ("compare battery health at the start and end of this month", ["soh"]),
  ("any errors when cruise assist disengaged last time", ["adas_events", "dtc_list"]),
  ("give me the temperature pressure and cooling records for that trip", ["battery_temp", "tire", "signal_lookup", "overview"]),
  ("when was the last recorded software update", ["overview", "no_data", "dtc_list"]), ("did any warnings occur after that update", "same"), ("could the update have caused those warnings", ["before_warning", "overview", "dtc_list"]),
  ("what is the current brake pad thickness", ["no_data"]),
  ("give me the sequence of events before and after the fault code", ["before_warning"])]),
}

standalone, chains = [], []
for pid, (role, rows) in P.items():
    rows = list(rows)
    n = 0
    for i, (q, gold) in enumerate(rows, 1):
        if i in (8, 9):
            continue
        n += 1
        standalone.append({"id": f"{pid}-{i:02d}", "cat": f"role_{role}", "text": q, "gold": gold})
    chains.append({"id": f"{pid}-chain", "turns": [{"q": rows[6][0], "gold": rows[6][1]}, {"q": rows[7][0], "same_as_prev": True},
                                                   {"q": rows[8][0], "gold": rows[8][1]}]})
note = ("AI-WRITTEN stress test (the pasted text says the questions are synthetic, not collected from people). Accepted answers written "
        "before any run. Rows 7-9 of each persona form a follow-up chain, tested separately as dialogues.")
(HERE / "set6_standalone.json").write_text(json.dumps({"_note": note, "items": standalone}, ensure_ascii=False, indent=1), encoding="utf-8")
(HERE / "set6_chains.json").write_text(json.dumps({"_note": note, "chains": chains}, ensure_ascii=False, indent=1), encoding="utf-8")
print(len(standalone), "standalone questions,", len(chains), "chains")
