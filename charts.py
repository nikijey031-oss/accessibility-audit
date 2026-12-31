"""Member 2 charts. Node counts and rule counts use separate denominators."""
from collections import Counter
import plotly.express as px
import streamlit as st
from scanner import summarize


def overview(axe):
    report = summarize(axe)
    counts = Counter((i["impact"] or "unknown").title() for i in report["issues"])
    left,right = st.columns(2)
    colors = {"Critical":"#ff7387","Serious":"#ffa066","Moderate":"#fddd65",
              "Minor":"#79bfff","Unknown":"#bcc7d8"}
    with left:
        st.subheader("Affected node entries")
        st.caption(" · ".join(f"{level} {counts[level]}" for level in colors if level != "Unknown" or counts[level]))
        if counts:
            names = [k for k in colors if counts[k]]
            fig = px.pie(names=names,values=[counts[k] for k in names],
                         color=names,color_discrete_map=colors,hole=.68)
            fig.update_traces(textinfo="none")
            fig.update_layout(height=250,margin=dict(t=12,b=10,l=5,r=5),
                              legend=dict(orientation="h",y=-.05))
            st.plotly_chart(fig,width="stretch")
    with right:
        st.subheader("Rule analysis")
        values = [report["rules_passed"],report["rules_failed"]]
        st.caption(f"Passed {values[0]} · Failed {values[1]}")
        names = ["Passed","Failed"]
        fig = px.bar(x=names,y=values,color=names,text=values,
                     color_discrete_map={"Passed":"#52dfbe","Failed":"#ff8799"})
        fig.update_traces(textposition="outside",cliponaxis=False)
        fig.update_layout(height=250,showlegend=False,xaxis_title=None,yaxis_title=None,
                          margin=dict(t=24,b=12,l=5,r=5))
        st.plotly_chart(fig,width="stretch")
