/**
 * Display order for the shared sector groups. The backend assigns each company
 * and stock to one of these (backend/app/services/sector_groups.py); screens
 * show only the groups that actually have companies, in this order.
 */
export const SECTOR_GROUP_ORDER: string[] = [
  'Banking',
  'NBFCs and other financials',
  'IT and technology',
  'Oil, gas and coal',
  'Power and renewables',
  'FMCG',
  'Consumer and retail',
  'Autos and EV',
  'Pharma and healthcare',
  'Metals and materials',
  'Industrials and infrastructure',
  'Telecom',
]

export const OTHER_SECTOR_GROUP = 'Other'

/** Groups present in `items`, in display order, with their counts. */
export function presentSectorGroups<T>(
  items: T[],
  groupOf: (item: T) => string | null | undefined,
): { group: string; count: number }[] {
  const counts = new Map<string, number>()
  for (const item of items) {
    const g = groupOf(item) || OTHER_SECTOR_GROUP
    counts.set(g, (counts.get(g) || 0) + 1)
  }
  const rank = (g: string) => {
    const i = SECTOR_GROUP_ORDER.indexOf(g)
    return i === -1 ? SECTOR_GROUP_ORDER.length : i
  }
  return [...counts.entries()]
    .map(([group, count]) => ({ group, count }))
    .sort((a, b) => rank(a.group) - rank(b.group) || a.group.localeCompare(b.group))
}
