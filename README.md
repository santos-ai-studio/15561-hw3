# Northwind Sales Analysis

Three business questions answered with Python, using the classic
**Northwind** sample database (a made-up food trading company, 830 orders
from July 1996 to May 1998):

1. **Do discounts lead to bigger orders, or just lower revenue?**
2. **How much revenue depends on the top customers and countries?**
3. **How often are orders shipped late, and does it vary by shipper or employee?**

The results are summarized on a one-page website, [`index.html`](index.html),
with a chart, finding and business implication for each question.

## Key results

| Question | Finding |
|---|---|
| 1. Discounts | The same product sells a median of **25% more units** when discounted, but a 5% discount works about as well as 25%. Discounts cost **$88,666** (7% of revenue). |
| 2. Concentration | The top 20% of customers (18 of 89) bring in **60% of revenue**. The USA, Germany and Austria bring in **47%**. |
| 3. Late shipping | **4.6%** of shipped orders (37 of 809) were late. Differences between shippers and employees are small enough to be chance. |

These are patterns in past data, not proof of cause and effect.

## What's in this repository

| Path | What it is |
|---|---|
| `analyze_northwind.py` | The full analysis: loads the data, prints the key numbers, saves the charts |
| `data/` | The Northwind tables as CSV files (input) |
| `charts/` | The three charts the script creates (output) |
| `index.html` | The results webpage (uses the images in `charts/`) |
| `requirements.txt` | The Python packages needed, with exact versions |

## How to reproduce the results

You need **Python 3.9 or newer** and a terminal. The commands below are for
macOS and Linux; Windows notes follow.

**1. Download the project**

```bash
git clone https://github.com/santos-ai-studio/15561-hw3.git
cd 15561-hw3
```

(Or click **Code → Download ZIP** on GitHub and unzip it.)

**2. Create a virtual environment.** This is a private folder of Python
packages just for this project, so nothing on your computer gets changed.

```bash
python3 -m venv .venv
```

**3. Install the packages**

```bash
.venv/bin/pip install -r requirements.txt
```

**4. Run the analysis**

```bash
.venv/bin/python analyze_northwind.py
```

This takes about 10 seconds. It prints every number quoted above and
on the webpage, and recreates the three charts in `charts/`. The "chance
tests" use a fixed random seed, so you get the same numbers every time.

**5. View the webpage.** Open `index.html` in any web browser (double-click
it, or drag it into a browser window). Keep it in the same folder as
`charts/`, or the images won't load.

**On Windows**, replace `.venv/bin/` with `.venv\Scripts\` in steps 3 and 4,
and use `python` instead of `python3` in step 2.

## How the analysis works

- **Revenue** for each order line = unit price × quantity × (1 − discount).
- **Q1** compares average units per order line at each discount level. For a
  fairer test it also compares each product with itself (discounted vs. full
  price), so cheap and expensive products don't get mixed up.
- **Q2** adds up revenue per customer and per country, ranks them, and
  measures the share the top ones hold.
- **Q3** marks an order as late when it shipped after its required date
  (orders not yet shipped are left out), then compares late rates.
- **Chance tests** (permutation tests): the labels (discounted / not, late /
  not) are shuffled at random thousands of times. If shuffled data often
  shows a gap as big as the real one, the real gap is probably luck. The
  share of shuffles that match is the *p-value*; small (near 0) means the
  pattern is unlikely to be chance.

## Data

The CSV files in `data/` are the standard Northwind sample tables (Orders,
Order Details, Customers, Employees, Shippers, Products), exported from
Google Sheets. The analysis uses all of them except Products.
