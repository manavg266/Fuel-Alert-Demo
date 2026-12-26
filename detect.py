"""Finds suspicious fuel losses with five simple rules. No machine learning."""
import pandas as pd

PARKED_SPEED = 2        # km/h or less counts as parked
WINDOW = 4              # quick drop: compare with 4 readings ago (20 minutes)
SLOW_MIN_HOURS = 2      # slow loss: only check stops at least this long
IDLE_ALLOWANCE = 2.5    # litres an hour we expect an idling engine to burn
COLUMNS = ["truck", "type", "start", "end", "litres", "lat", "lon"]


def detect(readings, bills, threshold=8.0, allow_idling=True):
    """threshold = smallest loss, in litres, that raises an alert."""
    alerts = []
    for truck, df in readings.groupby("truck"):
        df = df.sort_values("time").reset_index(drop=True)
        my_bills = bills[bills["truck"] == truck]

        def add(kind, first, last, litres):
            alerts.append({"truck": truck, "type": kind,
                           "start": df.loc[first, "time"], "end": df.loc[last, "time"],
                           "litres": round(float(litres), 1),
                           "lat": df.loc[last, "lat"], "lon": df.loc[last, "lon"]})

        # RULE 1: Sensor fault. A tank does not read zero and then refill itself.
        # Needs 2 zero readings in a row. Those readings are not used below.
        zero = df["fuel_litres"] <= 1
        run = (zero != zero.shift()).cumsum()
        for _, r in df[zero].groupby(run[zero]):
            if len(r) >= 2:
                add("Sensor fault", r.index[0], r.index[-1], 0)

        parked = df["speed_kmh"] <= PARKED_SPEED
        stop_id = (parked != parked.shift()).cumsum()
        good = parked & ~zero
        for _, stop in df[good].groupby(stop_id[good]):
            # Median of 3 readings removes a one-off glitch
            fuel = stop["fuel_litres"].rolling(3, center=True, min_periods=1).median()
            # Add back what an idling engine should have burned
            if allow_idling:
                minutes = stop["time"].diff().dt.total_seconds().fillna(0) / 60
                fuel = fuel + (minutes * stop["engine_on"] / 60 * IDLE_ALLOWANCE).cumsum()

            # RULE 2: Quick drop. RULE 3: same, but the device was offline.
            drop = fuel.shift(WINDOW) - fuel
            hit = drop >= threshold
            quick_loss = 0
            event_id = (hit != hit.shift()).cumsum()
            for _, event in drop[hit].groupby(event_id[hit]):
                rows = stop.loc[:event.index[-1]].index
                first = rows[rows.get_loc(event.index[0]) - WINDOW]
                gap = df.loc[first:event.index[-1], "time"].diff().max()
                kind = "Drop while offline" if gap >= pd.Timedelta("15min") else "Quick drop"
                add(kind, first, event.index[-1], event.max())
                quick_loss += event.max()

            # RULE 4: Slow loss. Compare the start and end of a long stop.
            # If the truck refuelled in this stop, start counting after that.
            bill_times = my_bills["time"][my_bills["time"].between(
                stop["time"].iloc[0], stop["time"].iloc[-1])]
            quiet = stop
            if len(bill_times):
                quiet = stop[stop["time"] >= bill_times.max() + pd.Timedelta("10min")]
            if len(quiet) == 0:
                continue
            hours = (quiet["time"].iloc[-1] - quiet["time"].iloc[0]) / pd.Timedelta("1h")
            if hours >= SLOW_MIN_HOURS:
                level = fuel.loc[quiet.index]
                loss = level.iloc[:6].median() - level.iloc[-6:].median()
                loss -= quick_loss        # do not count a quick drop twice
                if loss >= threshold:
                    add("Slow loss", quiet.index[0], quiet.index[-1], loss)

        # RULE 5: Short refuel. Did the tank rise by as much as the bill says?
        for _, bill in my_bills.iterrows():
            t, q = bill["time"], pd.Timedelta("15min")
            before = df[good & (df["time"] >= t - q) & (df["time"] < t)]
            after = df[good & (df["time"] >= t) & (df["time"] < t + q)]
            if len(before) and len(after):
                rise = after["fuel_litres"].median() - before["fuel_litres"].median()
                if bill["litres_billed"] - rise >= threshold:
                    add("Short refuel", before.index[0], after.index[-1],
                        bill["litres_billed"] - rise)

    return pd.DataFrame(alerts, columns=COLUMNS)


def score(alerts, planted):
    """Compares alerts with what we planted: (found, missed, false alarms).

    An alert must have the right truck, type AND time to count as found.
    """
    used, found = set(), 0
    for _, p in planted.iterrows():
        match = alerts[(alerts["truck"] == p["truck"]) & (alerts["type"] == p["type"])
                       & (alerts["start"] <= p["time"] + pd.Timedelta("10min"))
                       & (alerts["end"] >= p["time"])]
        if len(match):
            found += 1
            used.update(match.index)
    return found, len(planted) - found, len(alerts) - len(used)
