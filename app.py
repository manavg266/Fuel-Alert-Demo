import streamlit as st

from chart import fuel_chart
from detect import detect, score
from simulate import SCENARIOS, simulate

st.set_page_config(page_title="Fuel loss alerts (simulated)", layout="wide")
st.title("Fuel loss alerts for trucks")
st.warning("All data on this page is SIMULATED. No real trucks, customers or "
           "company data are used.")

readings, bills, planted = simulate()

truck = st.sidebar.selectbox("Truck", list(SCENARIOS))
threshold = st.sidebar.slider("Alert when the loss is at least (litres)", 2, 30, 8)
allow_idling = st.sidebar.checkbox("Allow for fuel burned by an idling engine", True)
price = st.sidebar.number_input("Diesel price, Rs per litre (assumed)", 50, 150, 90)

alerts = detect(readings, bills, threshold, allow_idling)
found, missed, false_alarms = score(alerts, planted)
litres = alerts["litres"].sum()

a, b, c = st.columns(3)
a.metric("Alerts, all trucks", len(alerts))
b.metric("Fuel flagged", f"{litres:.0f} L")
c.metric("Approximate value", f"Rs {litres * price:,.0f}")

mine = alerts[alerts["truck"] == truck]
st.subheader(truck)
st.write(f"**What we planted:** {SCENARIOS[truck]}")
st.write("**What the program found:** " + (", ".join(mine["type"]) or "no alerts"))
st.pyplot(fuel_chart(readings[readings["truck"] == truck], mine))

st.subheader("Alerts across all trucks")
if alerts.empty:
    st.info("No alerts at this setting.")
else:
    st.dataframe(alerts, hide_index=True)
    st.map(alerts, latitude="lat", longitude="lon", color="#d03b3b", size=6000)

st.subheader("Check against what was planted")
st.write(f"Planted: {len(planted)}. Found: {found}. Missed: {missed}. "
         f"False alarms: {false_alarms}.")
st.caption("This only shows that the logic works on data made for this demo. "
           "It is not a measure of real-world accuracy.")
