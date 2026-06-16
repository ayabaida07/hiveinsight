import React from 'react'

// Example queries: each is designed to illustrate one or more rules
// of the recommendation engine.
export const EXAMPLES = [
  {
    title: 'Raw read',
    desc: 'Triggers SELECT * + missing filter',
    sql: 'SELECT * FROM sales'
  },
  {
    title: 'Sorted aggregation',
    desc: 'Triggers ORDER BY without LIMIT',
    sql: 'SELECT region, SUM(amount) AS revenue\nFROM sales\nGROUP BY region\nORDER BY revenue'
  },
  {
    title: 'Clean join',
    desc: 'Well-formed query (3 tables)',
    sql: "SELECT s.sale_id, c.name, p.name AS product, s.amount\nFROM sales s\nJOIN customers c ON s.customer_id = c.customer_id\nJOIN products p ON s.product_id = p.product_id\nWHERE s.region = 'EU'"
  },
  {
    title: 'Distinct count',
    desc: 'Triggers COUNT(DISTINCT)',
    sql: 'SELECT COUNT(DISTINCT customer_id) AS clients\nFROM sales'
  },
  {
    title: 'Dangerous join',
    desc: 'Triggers the Cartesian product',
    sql: 'SELECT c.name, p.name\nFROM customers c\nJOIN products p'
  },
  {
    title: 'SSB · clean star query',
    desc: 'Needs the SSB dataset loaded',
    sql: 'SELECT d.d_year, c.c_region, SUM(lo.lo_revenue) AS revenue\nFROM lineorder lo\nJOIN dwdate d   ON lo.lo_orderdate = d.d_datekey\nJOIN customer c ON lo.lo_custkey   = c.c_custkey\nWHERE d.d_year >= 1993 AND lo.lo_discount BETWEEN 1 AND 3\nGROUP BY d.d_year, c.c_region\nORDER BY d.d_year, c.c_region\nLIMIT 100'
  },
  {
    title: 'SSB · analyst trap',
    desc: 'Triggers 4 rules on the big star',
    sql: "SELECT *\nFROM lineorder lo\nJOIN customer c ON lo.lo_custkey = c.c_custkey\nJOIN part p\nWHERE c.c_region = 'EUROPE'\n  AND year(to_date(cast(lo.lo_orderdate AS STRING))) = 1994\nORDER BY lo.lo_revenue"
  }
]

export default function Examples({ onPick }) {
  return (
    <div className="card card-pad">
      <p className="section-label">Examples</p>
      <p className="section-note">Click to load a query</p>
      <div className="ex">
        {EXAMPLES.map((e) => (
          <button key={e.title} onClick={() => onPick(e.sql)}>
            <b>{e.title}</b>
            {e.desc}
          </button>
        ))}
      </div>
    </div>
  )
}
