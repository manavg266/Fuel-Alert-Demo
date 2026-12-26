# Fuel loss alerts for trucks (simulated data)

A small demo that finds suspicious fuel losses, and tries not to blame innocent trucks.
**All data is simulated. No real trucks or company data are used.**

## Run it

1. Install Python 3.10 or newer.
2. Open a terminal in this folder.
3. Install the packages: `pip install -r requirements.txt`
4. Start the app: `streamlit run app.py`

It opens in the browser at http://localhost:8501. The map background needs internet.

## The eight trucks

| Truck | Story | Expected result |
|---|---|---|
| 01 | 35 L drained in 10 minutes | Quick drop |
| 02 | 12 L theft, plus a sensor glitch | Quick drop; glitch ignored |
| 03 | 20 L drained over 4 hours | Slow loss |
| 04 | Bill shows 25 L more than was filled | Short refuel |
| 05 | Device offline, 30 L gone on return | Drop while offline |
| 06 | Engine idling all night | No alert |
| 07 | Sensor reads zero for an hour | Sensor fault |
| 08 | Normal | No alert |

## The five rules (all in `detect.py`)

1. Sensor fault: two or more zero readings in a row.
2. Quick drop: parked, and fuel is 8 L or more below its level 20 minutes ago.
3. Drop while offline: the same, but readings are missing in between.
4. Slow loss: the end of a long stop is 8 L or more below its start.
5. Short refuel: the tank rose by 8 L or more less than the bill says.

An idling engine is allowed 2.5 L an hour before anything counts as a loss.

## Files

- `simulate.py`: makes the readings and fuel bills, and plants the problems
- `detect.py`: the rules, and the check against what was planted
- `chart.py`: the fuel chart
- `app.py`: the Streamlit page

## To add a scenario

1. In `LOSSES` in `simulate.py`, add a line: truck, type, day (0 to 3), start time, minutes, litres.
2. Choose a time when trucks are parked: 22:00 to 05:00, or 13:00 to 14:00.
3. Update that truck's sentence in `SCENARIOS`.
4. Run the app and see whether the rules find it. If not, work out why.

## Limits

- Theft while the truck is moving is not covered.
- A theft below the threshold is missed.
- Real sensors are affected by slopes, temperature and poor calibration.
- Finding planted problems does not show real-world accuracy.
