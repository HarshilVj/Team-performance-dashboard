# pyrefly: ignore [missing-import]
import plotly.graph_objects as go
# pyrefly: ignore [missing-import]
import streamlit as st

from team_performance.dashboard.logic.heatmap import prepare_heatmap_data


def render_heatmap(df, is_sites=False):
    st.subheader("Engagement Heatmap - Sites" if is_sites else "Engagement Heatmap")

    st.markdown(
        """
        This heatmap shows how each employee's work is distributed across engagement-duration buckets.

        **Color = percentage of total tickets**  
        **Text = percentage + count**
        """
    )

    st.markdown("#### Filters")
    col_left, col_right = st.columns(2)

    with col_left:
        st.markdown("**Employee Type**")
        chk_ot = st.checkbox("OT", value=True, key="hm_ot")
        chk_regular = st.checkbox("REGULAR", value=True, key="hm_regular")

    with col_right:
        st.markdown("**Tenure**")
        chk_new = st.checkbox("< 60 Days", value=True, key="hm_new")
        chk_tenured = st.checkbox(">= 60 Days", value=True, key="hm_tenured")

    st.divider()

    selected_types = []
    selected_tenures = []

    if chk_ot:
        selected_types.append("OT")
    if chk_regular:
        selected_types.append("REGULAR")
    if chk_new:
        selected_tenures.append("< 60 Days")
    if chk_tenured:
        selected_tenures.append(">= 60 Days")

    if not selected_types or not selected_tenures:
        st.warning("Please select at least one employee type and one tenure filter.")
        return

    mask = df["shift_type"].isin(selected_types) & df["threshold_tenure_days"].isin(selected_tenures)
    sub_df = df[mask].copy()

    type_label = " + ".join(selected_types)
    tenure_label = " + ".join(selected_tenures)
    filter_label = f"{type_label} | {tenure_label}"

    result = prepare_heatmap_data(sub_df)
    if result[0] is None:
        st.warning("No data available for the selected filters.")
        return

    pct_df, cnt_df, totals, bucket_labels = result
    st.markdown(f"### Engagement Heatmap - {filter_label}")

    # --- ADD TOTAL COLUMN TO HEATMAP ---
    pct_df.insert(0, "Total", 0.0)  # 0% so it gets the lightest color
    cnt_df.insert(0, "Total", totals)
    bucket_labels.insert(0, "Total")

    text = []
    for row_idx in range(len(pct_df)):
        row_text = []
        for col_idx in range(len(bucket_labels)):
            if bucket_labels[col_idx] == "Total":
                row_text.append(f"<b>{int(cnt_df.iloc[row_idx, col_idx]):,}</b>")
            else:
                row_text.append(f"{pct_df.iloc[row_idx, col_idx]:.1f}%<br>{int(cnt_df.iloc[row_idx, col_idx]):,}")
        text.append(row_text)

    customdata = [
        [
            [int(cnt_df.iloc[row_idx, col_idx]), int(totals.iloc[row_idx])]
            for col_idx in range(len(bucket_labels))
        ]
        for row_idx in range(len(pct_df))
    ]

    height = min(950, max(420, len(pct_df) * 30 + 140))
    fig = go.Figure(
        data=go.Heatmap(
            z=pct_df.to_numpy(),
            x=bucket_labels,
            y=pct_df.index.tolist(),
            colorscale="YlOrRd",
            colorbar=dict(title="% of tickets"),
            text=text,
            texttemplate="%{text}",
            textfont=dict(size=10),
            customdata=customdata,
            hovertemplate=(
                "<b>%{y}</b><br>"
                "Bucket: %{x}<br>"
                "Share: %{z:.1f}%<br>"
                "Count: %{customdata[0]:,}<br>"
                "Total: %{customdata[1]:,}<extra></extra>"
            ),
        )
    )
    fig.update_layout(
        template="plotly_dark",
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        height=height,
        xaxis=dict(title="Engagement Bucket", tickangle=-35),
        yaxis=dict(title="Employee", automargin=True),
        margin=dict(t=30, b=95, l=160, r=35),
    )
    st.plotly_chart(fig, width="stretch", key="heatmap_actions_chart")

    with st.expander("View bucket counts"):
        cnt_display = cnt_df.copy()
        cnt_display.insert(0, "TOTAL", totals.to_numpy())
        cnt_display = cnt_display.reset_index()
        cnt_display = cnt_display.rename(columns={cnt_display.columns[0]: "Employee"})
        st.dataframe(cnt_display, width="stretch", hide_index=True, height=height)
