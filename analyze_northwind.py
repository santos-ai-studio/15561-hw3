"""Answer three business questions about the Northwind sales data.

Reads the CSVs in ``data/``, prints the key numbers, and saves one
chart per question to ``charts/``.
"""

from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # Draw charts to files instead of opening windows.
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

DATA_DIR = Path(__file__).parent / "data"
CHART_DIR = Path(__file__).parent / "charts"


# ----------------------------------------------------------------------
# Step 0: load the tables and build one "sales lines" table
# ----------------------------------------------------------------------
def load_data():
    """Load the Northwind tables needed for the analysis.

    Args:
        None.

    Returns:
        dict[str, pandas.DataFrame]: Tables keyed by ``"orders"``,
        ``"details"``, ``"customers"``, ``"shippers"`` and
        ``"employees"``. Order dates are parsed as datetimes, and
        customers keep only ID, company name and country.
    """
    orders = pd.read_csv(
        DATA_DIR / "Orders.csv",
        parse_dates=["OrderDate", "RequiredDate", "ShippedDate"],
        date_format="%m/%d/%Y",
    )
    details = pd.read_csv(DATA_DIR / "Orders Details.csv")
    customers = pd.read_csv(DATA_DIR / "Customers.csv")
    shippers = pd.read_csv(DATA_DIR / "Shippers.csv")
    employees = pd.read_csv(DATA_DIR / "Employees.csv")
    return {
        "orders": orders,
        "details": details,
        "customers": customers[["CustomerID", "CompanyName", "Country"]],
        "shippers": shippers,
        "employees": employees,
    }


def add_revenue(details):
    """Add list-price, revenue and discount-cost columns to order lines.

    Args:
        details (pandas.DataFrame): Order lines with ``UnitPrice``,
            ``Quantity`` and ``Discount`` (a fraction, e.g. 0.15).

    Returns:
        pandas.DataFrame: Copy of ``details`` with ``ListValue`` (price
        times quantity), ``Revenue`` (after discount) and
        ``DiscountCost`` (money given away) added.
    """
    out = details.copy()
    out["ListValue"] = out["UnitPrice"] * out["Quantity"]
    out["Revenue"] = out["ListValue"] * (1 - out["Discount"])
    out["DiscountCost"] = out["ListValue"] - out["Revenue"]
    return out


# ----------------------------------------------------------------------
# Question 1: do discounts lead to bigger orders?
# ----------------------------------------------------------------------
def discount_analysis(lines):
    """Compare quantity and revenue for discounted vs. full-price lines.

    Args:
        lines (pandas.DataFrame): Order lines from ``add_revenue``.

    Returns:
        dict: ``by_level`` (DataFrame of line count, mean quantity and
        mean revenue per discount level), ``same_product_lift``
        (float, median percent change in quantity when the same
        product is discounted), ``products_compared`` (int, products
        sold both with and without a discount), ``order_level``
        (DataFrame comparing whole orders with and without any
        discount), ``total_discount_cost`` (float, money given away
        in discounts) and ``total_revenue`` (float, after discounts).
    """
    by_level = lines.groupby("Discount").agg(
        lines=("Quantity", "size"),
        avg_quantity=("Quantity", "mean"),
        avg_revenue=("Revenue", "mean"),
    )

    lines = lines.assign(Discounted=lines["Discount"] > 0)
    lift = product_lifts(lines, lines["Discounted"].to_numpy())

    orders = lines.groupby("OrderID").agg(
        any_discount=("Discounted", "any"),
        quantity=("Quantity", "sum"),
        revenue=("Revenue", "sum"),
    )
    order_level = orders.groupby("any_discount").agg(
        orders=("quantity", "size"),
        avg_items=("quantity", "mean"),
        avg_revenue=("revenue", "mean"),
    )
    return {
        "by_level": by_level,
        "same_product_lift": lift.median(),
        "products_compared": len(lift),
        "order_level": order_level,
        "total_discount_cost": lines["DiscountCost"].sum(),
        "total_revenue": lines["Revenue"].sum(),
    }


def product_lifts(lines, discounted):
    """Compute each product's quantity change when it is discounted.

    Compares every product with itself, so cheap and expensive
    products don't mix. Products sold only one way are left out.

    Args:
        lines (pandas.DataFrame): Order lines with ``ProductID`` and
            ``Quantity``.
        discounted (numpy.ndarray): True for each line that counts as
            discounted, aligned with the rows of ``lines``.

    Returns:
        pandas.Series: Percent change in mean quantity per line
        (discounted vs. full price), indexed by ``ProductID``.
    """
    per_product = lines.assign(Flag=discounted).pivot_table(
        index="ProductID", columns="Flag",
        values="Quantity", aggfunc="mean",
    ).dropna()
    return (per_product[True] / per_product[False] - 1) * 100


def group_rate_spread(groups, flags):
    """Return the gap between the highest and lowest group rate.

    Args:
        groups (pandas.Series): Group label for each row, e.g. a
            shipper name.
        flags (numpy.ndarray): True/False outcome for each row,
            aligned with ``groups``.

    Returns:
        float: Largest group rate minus smallest group rate, as a
        fraction.
    """
    rates = pd.Series(flags).groupby(groups.to_numpy()).mean()
    return rates.max() - rates.min()


def permutation_p_value(statistic, labels, n_shuffles, seed=0):
    """Estimate how often chance alone gives a result this large.

    Shuffles ``labels`` at random ``n_shuffles`` times and counts how
    often ``statistic`` is at least as large as on the real labels.

    Args:
        statistic (Callable[[numpy.ndarray], float]): Measure computed
            from a set of labels; bigger means a stronger effect.
        labels (numpy.ndarray): Real labels, e.g. late / not late.
        n_shuffles (int): Number of random shuffles to try.
        seed (int): Random seed, so results repeat exactly.

    Returns:
        float: Share of shuffles that matched or beat the real result
        (the p-value), from 0 to 1.
    """
    rng = np.random.default_rng(seed)
    observed = statistic(labels)
    hits = sum(statistic(rng.permutation(labels)) >= observed
               for _ in range(n_shuffles))
    return hits / n_shuffles


def chart_discounts(result, path):
    """Save a bar chart of average quantity per line by discount level.

    Discount levels with fewer than 20 order lines are left out.

    Args:
        result (dict): Output of ``discount_analysis``.
        path (pathlib.Path): Where to save the PNG.

    Returns:
        None. Writes the chart to ``path``.
    """
    # Skip rare levels (e.g. 1%, 2%) that have only a handful of lines.
    data = result["by_level"].query("lines >= 20")
    labels = [f"{d:.0%}" for d in data.index]
    colors = ["#888888"] + ["#2a7ab9"] * (len(data) - 1)

    fig, ax = plt.subplots(figsize=(8, 5))
    bars = ax.bar(labels, data["avg_quantity"], color=colors)
    for bar, n in zip(bars, data["lines"]):
        ax.annotate(
            f"{bar.get_height():.1f}\n(n={n})",
            (bar.get_x() + bar.get_width() / 2, bar.get_height()),
            ha="center", va="bottom", fontsize=9,
        )
    ax.set_title("Q1. Do discounts lead to bigger orders?\n"
                 "Average units per order line, by discount level")
    ax.set_xlabel("Discount given on the line")
    ax.set_ylabel("Average quantity (units)")
    ax.set_ylim(0, data["avg_quantity"].max() * 1.25)
    ax.text(
        0.99, 0.97,
        f"Discounts cost ${result['total_discount_cost']:,.0f} "
        "in total",
        transform=ax.transAxes, ha="right", va="top", fontsize=9,
    )
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


# ----------------------------------------------------------------------
# Question 2: how much revenue depends on top customers and countries?
# ----------------------------------------------------------------------
def concentration_analysis(lines, orders, customers):
    """Measure revenue concentration across customers and countries.

    Args:
        lines (pandas.DataFrame): Order lines from ``add_revenue``.
        orders (pandas.DataFrame): Orders with ``OrderID`` and
            ``CustomerID``.
        customers (pandas.DataFrame): Customers with ``CustomerID``,
            ``CompanyName`` and ``Country``.

    Returns:
        dict: ``by_customer`` and ``by_country`` (Series of revenue,
        largest first), ``total`` (float, all revenue),
        ``customers_with_orders`` (int), ``top20pct_n`` (int, number
        of customers in the top 20%), and revenue shares as fractions:
        ``top5_share``, ``top10_share``, ``top20pct_share`` and
        ``top3_country_share``.
    """
    order_revenue = lines.groupby("OrderID")["Revenue"].sum()
    merged = (orders[["OrderID", "CustomerID"]]
              .merge(order_revenue, on="OrderID")
              .merge(customers, on="CustomerID", how="left"))
    total = merged["Revenue"].sum()

    by_customer = (merged.groupby("CompanyName")["Revenue"].sum()
                   .sort_values(ascending=False))
    by_country = (merged.groupby("Country")["Revenue"].sum()
                  .sort_values(ascending=False))
    top_20pct = max(1, round(len(by_customer) * 0.2))
    return {
        "by_customer": by_customer,
        "by_country": by_country,
        "total": total,
        "customers_with_orders": len(by_customer),
        "top5_share": by_customer.head(5).sum() / total,
        "top10_share": by_customer.head(10).sum() / total,
        "top20pct_n": top_20pct,
        "top20pct_share": by_customer.head(top_20pct).sum() / total,
        "top3_country_share": by_country.head(3).sum() / total,
    }


def chart_concentration(result, path):
    """Save a two-panel chart of customer and country revenue shares.

    Args:
        result (dict): Output of ``concentration_analysis``.
        path (pathlib.Path): Where to save the PNG.

    Returns:
        None. Writes the chart to ``path``.
    """
    fig, (left, right) = plt.subplots(1, 2, figsize=(13, 5.5))

    # Left: cumulative share as we add customers from biggest to smallest.
    cumulative = result["by_customer"].cumsum() / result["total"] * 100
    ranks = range(1, len(cumulative) + 1)
    left.plot(ranks, cumulative.values, color="#2a7ab9", linewidth=2)
    n = result["top20pct_n"]
    share = result["top20pct_share"] * 100
    left.axvline(n, color="#c0392b", linestyle="--")
    left.annotate(f"Top {n} customers (20%)\n= {share:.0f}% of revenue",
                  (n, share), xytext=(n + 8, share - 20),
                  arrowprops={"arrowstyle": "->"})
    left.set_title("Cumulative revenue share by customer")
    left.set_xlabel("Customers, ranked from biggest to smallest")
    left.set_ylabel("% of total revenue")
    left.set_ylim(0, 105)
    left.grid(alpha=0.3)

    # Right: top 10 countries by share of revenue.
    countries = (result["by_country"].head(10) / result["total"] * 100)
    right.barh(countries.index[::-1], countries.values[::-1],
               color="#2a7ab9")
    for i, v in enumerate(countries.values[::-1]):
        right.text(v + 0.3, i, f"{v:.1f}%", va="center", fontsize=9)
    right.set_title("Top 10 countries by share of revenue")
    right.set_xlabel("% of total revenue")
    right.set_xlim(0, countries.max() * 1.2)

    fig.suptitle("Q2. How much revenue depends on top customers "
                 "and countries?", fontsize=13)
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


# ----------------------------------------------------------------------
# Question 3: how often are orders late?
# ----------------------------------------------------------------------
def lateness_analysis(orders, shippers, employees):
    """Compute late-shipment rates overall, by shipper and by employee.

    An order is late when ``ShippedDate`` is after ``RequiredDate``.
    Orders that have not shipped yet are left out.

    Args:
        orders (pandas.DataFrame): Orders with date, ``ShipVia`` and
            ``EmployeeID`` columns.
        shippers (pandas.DataFrame): Shippers with ``ShipperID`` and
            ``CompanyName``.
        employees (pandas.DataFrame): Employees with ``EmployeeID``,
            ``FirstName`` and ``LastName``.

    Returns:
        dict: ``shipped``, ``unshipped`` and ``late`` (int, order
        counts), ``late_rate`` (float, fraction of shipped orders),
        ``avg_days_late`` (float, among late orders only), and
        ``by_shipper`` / ``by_employee`` (DataFrames of order count,
        late count and late rate, highest rate first), and
        ``detail`` (DataFrame, one row per shipped order with
        ``Late``, ``Shipper`` and ``Employee``).
    """
    shipped = orders.dropna(subset=["ShippedDate"]).copy()
    shipped["DaysLate"] = (shipped["ShippedDate"]
                           - shipped["RequiredDate"]).dt.days
    shipped["Late"] = shipped["DaysLate"] > 0

    names = shippers.rename(columns={"ShipperID": "ShipVia",
                                     "CompanyName": "Shipper"})
    staff = employees.assign(
        Employee=employees["FirstName"] + " " + employees["LastName"])
    shipped = (shipped.merge(names[["ShipVia", "Shipper"]], on="ShipVia")
               .merge(staff[["EmployeeID", "Employee"]], on="EmployeeID"))

    def rate_table(column):
        """Summarize late shipments per group.

        Args:
            column (str): Column of ``shipped`` to group by, e.g.
                ``"Shipper"``.

        Returns:
            pandas.DataFrame: ``orders``, ``late`` and ``late_rate``
            per group, sorted by ``late_rate``, highest first.
        """
        table = shipped.groupby(column).agg(orders=("Late", "size"),
                                            late=("Late", "sum"))
        table["late_rate"] = table["late"] / table["orders"]
        return table.sort_values("late_rate", ascending=False)

    return {
        "shipped": len(shipped),
        "unshipped": len(orders) - len(shipped),
        "late": int(shipped["Late"].sum()),
        "late_rate": shipped["Late"].mean(),
        "avg_days_late": shipped.loc[shipped["Late"], "DaysLate"].mean(),
        "by_shipper": rate_table("Shipper"),
        "by_employee": rate_table("Employee"),
        "detail": shipped,
    }


def chart_lateness(result, path):
    """Save a two-panel chart of late rates by shipper and by employee.

    Args:
        result (dict): Output of ``lateness_analysis``.
        path (pathlib.Path): Where to save the PNG.

    Returns:
        None. Writes the chart to ``path``.
    """
    overall = result["late_rate"] * 100
    fig, (left, right) = plt.subplots(
        1, 2, figsize=(13, 5.5), gridspec_kw={"width_ratios": [1, 2]})

    for ax, key, title in [(left, "by_shipper", "By shipper"),
                           (right, "by_employee", "By employee")]:
        table = result[key].sort_values("late_rate")
        ax.barh(table.index, table["late_rate"] * 100, color="#2a7ab9")
        for i, (rate, late, n) in enumerate(zip(
                table["late_rate"], table["late"], table["orders"])):
            ax.text(rate * 100 + 0.2, i, f"{rate:.1%}  ({late}/{n})",
                    va="center", fontsize=9)
        ax.axvline(overall, color="#c0392b", linestyle="--",
                   label=f"Company average {overall:.1f}%")
        ax.set_title(title)
        ax.set_xlabel("% of shipped orders that were late")
        ax.set_xlim(0, table["late_rate"].max() * 100 * 1.8)
        ax.legend(loc="lower right", fontsize=9)

    fig.suptitle("Q3. How often are orders shipped late?", fontsize=13)
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


# ----------------------------------------------------------------------
# Run everything and print the key numbers
# ----------------------------------------------------------------------
def main():
    """Run all three analyses, print key numbers and save the charts.

    Args:
        None.

    Returns:
        None. Prints results and writes three PNGs to ``charts/``.
    """
    CHART_DIR.mkdir(exist_ok=True)
    tables = load_data()
    lines = add_revenue(tables["details"])
    print(f"Loaded {len(tables['orders'])} orders, {len(lines)} order "
          f"lines, {len(tables['customers'])} customers.")
    print(f"Total revenue (after discounts): ${lines['Revenue'].sum():,.0f}")

    print("\n=== Q1. Do discounts lead to bigger orders? ===")
    q1 = discount_analysis(lines)
    print(q1["by_level"].round(1).to_string())
    print(f"\nSame product, discounted vs. full price: median "
          f"{q1['same_product_lift']:+.0f}% units "
          f"({q1['products_compared']} products compared)")
    print("\nWhole orders, with vs. without any discount:")
    print(q1["order_level"].round(1).to_string())
    print(f"\nMoney given away in discounts: "
          f"${q1['total_discount_cost']:,.0f} "
          f"({q1['total_discount_cost'] / q1['total_revenue']:.1%} "
          "of revenue)")
    discounted = (lines["Discount"] > 0).to_numpy()
    p_q1 = permutation_p_value(
        lambda flags: product_lifts(lines, flags).median(),
        discounted, n_shuffles=1000)
    print(f"Chance test: p = {p_q1:.3f} (share of 1,000 shuffles with "
          "a lift at least this big)")
    chart_discounts(q1, CHART_DIR / "q1_discounts.png")

    print("\n=== Q2. How concentrated is revenue? ===")
    q2 = concentration_analysis(lines, tables["orders"],
                                tables["customers"])
    print(f"Customers who ordered: {q2['customers_with_orders']}")
    print(f"Top 5 customers:  {q2['top5_share']:.1%} of revenue")
    print(f"Top 10 customers: {q2['top10_share']:.1%} of revenue")
    print(f"Top 20% ({q2['top20pct_n']} customers): "
          f"{q2['top20pct_share']:.1%} of revenue")
    print(f"Top 3 countries:  {q2['top3_country_share']:.1%} of revenue")
    print("\nTop 5 customers:")
    print((q2["by_customer"].head(5).round(0)).to_string())
    print("\nTop 5 countries:")
    print((q2["by_country"].head(5).round(0)).to_string())
    chart_concentration(q2, CHART_DIR / "q2_concentration.png")

    print("\n=== Q3. How often are orders shipped late? ===")
    q3 = lateness_analysis(tables["orders"], tables["shippers"],
                           tables["employees"])
    print(f"Late: {q3['late']} of {q3['shipped']} shipped orders "
          f"({q3['late_rate']:.1%}); {q3['unshipped']} not yet shipped")
    print(f"Late orders were on average {q3['avg_days_late']:.1f} "
          "days late")
    print("\nBy shipper:")
    print(q3["by_shipper"].round(3).to_string())
    print("\nBy employee:")
    print(q3["by_employee"].round(3).to_string())
    detail = q3["detail"]
    late = detail["Late"].to_numpy()
    for column in ["Shipper", "Employee"]:
        p_value = permutation_p_value(
            lambda flags, col=column: group_rate_spread(detail[col],
                                                        flags),
            late, n_shuffles=5000)
        print(f"Chance test, gap between {column.lower()}s: "
              f"p = {p_value:.2f}")
    chart_lateness(q3, CHART_DIR / "q3_late_shipping.png")

    print(f"\nCharts saved to {CHART_DIR}/")


if __name__ == "__main__":
    main()
