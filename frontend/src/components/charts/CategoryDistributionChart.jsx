import {
  Cell,
  Legend,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
} from 'recharts'
import { useReducedMotion } from '../../hooks/useReducedMotion.js'
import { formatCurrencyINR } from '../../lib/format.js'

const COLOURS = [
  '#4f46e5',
  '#6366f1',
  '#0f766e',
  '#0e7490',
  '#334155',
  '#7c3aed',
  '#0891b2',
  '#94a3b8',
]

const tooltipStyle = {
  borderRadius: 10,
  border: '1px solid #e2e8f0',
  boxShadow: '0 12px 28px -16px rgb(15 23 42 / 0.25)',
  fontSize: 12,
}

// Inventory value by category from GET /dashboard/category-distribution.
function CategoryDistributionChart({ data }) {
  const reducedMotion = useReducedMotion()
  const rows = data.map((item) => ({
    name: item.category_name,
    value: Number(item.inventory_value) || 0,
    productCount: item.product_count,
    totalUnits: item.total_units,
  }))
  const total = rows.reduce((sum, row) => sum + row.value, 0)

  if (total <= 0) {
    return (
      <p className="text-sm text-slate-500">
        No inventory value to chart yet.
      </p>
    )
  }

  const summary = rows
    .map((row) => `${row.name}: ${formatCurrencyINR(row.value)}`)
    .join('. ')

  return (
    <div
      className="h-80 w-full sm:h-96"
      role="img"
      aria-label={`Inventory value by category. ${summary}.`}
    >
      <ResponsiveContainer width="100%" height="100%">
        <PieChart>
          <Pie
            data={rows}
            dataKey="value"
            nameKey="name"
            cx="50%"
            cy="45%"
            innerRadius="44%"
            outerRadius="70%"
            paddingAngle={2}
            isAnimationActive={!reducedMotion}
            animationDuration={450}
            animationEasing="ease-out"
          >
            {rows.map((row, index) => (
              <Cell key={row.name} fill={COLOURS[index % COLOURS.length]} />
            ))}
          </Pie>
          <Tooltip
            contentStyle={tooltipStyle}
            formatter={(value, name, entry) => [
              formatCurrencyINR(value),
              `${name} (${entry?.payload?.productCount ?? 0} products, ${entry?.payload?.totalUnits ?? 0} units)`,
            ]}
          />
          <Legend
            verticalAlign="bottom"
            iconType="circle"
            iconSize={8}
            wrapperStyle={{ fontSize: 12, paddingTop: 8 }}
          />
        </PieChart>
      </ResponsiveContainer>
    </div>
  )
}

export default CategoryDistributionChart
