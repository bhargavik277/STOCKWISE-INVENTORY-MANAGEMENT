import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { useReducedMotion } from '../../hooks/useReducedMotion.js'
import { formatShortDate } from '../../lib/format.js'

const tooltipStyle = {
  borderRadius: 10,
  border: '1px solid #e2e8f0',
  boxShadow: '0 12px 28px -16px rgb(15 23 42 / 0.25)',
  fontSize: 12,
}

// Daily STOCK_IN and STOCK_OUT totals from GET /dashboard/stock-movements.
function StockMovementChart({ data }) {
  const reducedMotion = useReducedMotion()
  const summary = data
    .map(
      (day) =>
        `${formatShortDate(day.date)}: in ${day.stock_in}, out ${day.stock_out}`,
    )
    .join('. ')

  return (
    <div
      className="h-80 w-full sm:h-96"
      role="img"
      aria-label={`Daily stock movement chart. ${summary}.`}
    >
      <ResponsiveContainer width="100%" height="100%">
        <BarChart
          data={data}
          margin={{ top: 8, right: 8, bottom: 4, left: 0 }}
          barCategoryGap={4}
        >
          <CartesianGrid strokeDasharray="3 3" stroke="#eef2f7" vertical={false} />
          <XAxis
            dataKey="date"
            tickFormatter={formatShortDate}
            tickLine={false}
            axisLine={false}
            tick={{ fill: '#64748b', fontSize: 11 }}
            minTickGap={18}
          />
          <YAxis
            allowDecimals={false}
            tickLine={false}
            axisLine={false}
            width={42}
            tick={{ fill: '#64748b', fontSize: 11 }}
          />
          <Tooltip
            labelFormatter={formatShortDate}
            contentStyle={tooltipStyle}
            cursor={{ fill: 'rgba(148, 163, 184, 0.12)' }}
          />
          <Legend
            wrapperStyle={{ fontSize: 12, paddingTop: 8 }}
            iconType="circle"
            iconSize={8}
          />
          <Bar
            dataKey="stock_in"
            name="STOCK_IN"
            radius={[3, 3, 0, 0]}
            fill="#4f46e5"
            isAnimationActive={!reducedMotion}
            animationDuration={450}
            animationEasing="ease-out"
          />
          <Bar
            dataKey="stock_out"
            name="STOCK_OUT"
            radius={[3, 3, 0, 0]}
            fill="#f43f5e"
            isAnimationActive={!reducedMotion}
            animationDuration={450}
            animationEasing="ease-out"
          />
        </BarChart>
      </ResponsiveContainer>
    </div>
  )
}

export default StockMovementChart
