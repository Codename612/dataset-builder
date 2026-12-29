import psycopg
import pandas as pd
import streamlit as st
from builder.search import search
from builder import sql_data_handler as SQL

con = psycopg.connect("databases.db", uri=True)
df = pd.read_sql("SELECT * FROM datasets", con)

st.title("Saved datasets")
query = st.text_input("Search names and description")
sources = st.multiselect("Sources", df["source"].unique())
command = st.text_input("Run SQL Command")
text = ""
keyword = st.text_input("Search keyword")
limit = st.text_input("Limit")

if query:
    text = df['name'] + " " + df["description"]
    df = df[text.str.contains(query, case=False, regex=False)]
if sources:
    df = df[df['source'].isin(sources)]
if limit and keyword:
    datasets, errors = search(keyword=keyword, limit=int(limit))
    st.text(f"Found {len(datasets)} datasets")
    st.text(f"Encountered {len(errors)} errors:")
    for error in errors:
        st.text(error)
    SQL.save_datasets(datasets)
if command:
    try:
        cur = con.execute(command)
        text = cur.fetchall()
        st.text(f"Output:\n{text}")
    except Exception as e:
        st.text(f"Error: {e}")

st.metric("Datasets", len(df))
st.bar_chart(df["source"].value_counts())
st.dataframe(df, column_config={"url": st.column_config.LinkColumn()}, hide_index=True)