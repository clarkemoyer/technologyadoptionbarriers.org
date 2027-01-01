import { H2_CLASSES, H3_CLASSES, PARAGRAPH_CLASSES } from '@/lib/articleStyles'
import { DATA_UNAVAILABLE } from '@/lib/sentinelMarker'

/**
 * Per-item statistics across result groups.
 *
 * Reads `sample_details[<group>].item_descriptives` from
 * sensitivity-analysis.json (live) or crp-sensitivity-analysis.json (CRP),
 * produced by `_build_item_descriptives` in
 * scripts/analysis/tabs_v2_unified_data_analysis.py. Every value is an
 * aggregate (mean, SD, N per item); no respondent-level data is rendered.
 *
 * The delta column is the spread (max - min) of the item mean across the
 * groups shown, a quick check of how sensitive an item is to the data
 * cleaning rules.
 */

export interface ItemDescriptive {
  item: string
  text: string
  mean: number | null
  sd: number | null
  n: number
}

export interface ItemDescriptivesBlock {
  barriers?: ItemDescriptive[]
  readiness?: ItemDescriptive[]
  maturity?: ItemDescriptive[]
}

export type ItemStatsGroup = { key: string; label: string }

interface ItemStatisticsProps {
  groups: ItemStatsGroup[]
  /** Item descriptives keyed by result-group key. A missing key means the group has no block. */
  blocksByGroup: Record<string, ItemDescriptivesBlock | undefined>
}

const CONSTRUCTS: { key: keyof ItemDescriptivesBlock; label: string; scale: string }[] = [
  {
    key: 'barriers',
    label: 'Barriers',
    scale: '1 = Not a Barrier, 5 = Major Barrier',
  },
  {
    key: 'readiness',
    label: 'Readiness',
    scale: '1 = Very Low Readiness/Capability, 5 = Very High Readiness/Capability',
  },
  {
    key: 'maturity',
    label: 'Maturity',
    scale: '1 = Initial/Ad Hoc, 5 = Optimizing/Innovating',
  },
]

/** Spread thresholds (scale points on a 1-5 scale) for the sensitivity badge. */
export const DELTA_MINOR = 0.1
export const DELTA_NOTABLE = 0.2

export const computeDelta = (means: (number | null | undefined)[]): number | null => {
  const vals = means.filter((m): m is number => typeof m === 'number' && Number.isFinite(m))
  if (vals.length < 2) return null
  return Math.max(...vals) - Math.min(...vals)
}

type DeltaBand = { label: string; classes: string }

export const deltaBand = (delta: number | null): DeltaBand | null => {
  if (delta === null) return null
  if (delta >= DELTA_NOTABLE)
    return { label: 'Notable', classes: 'bg-amber-100 text-amber-900 border-amber-300' }
  if (delta >= DELTA_MINOR)
    return { label: 'Minor', classes: 'bg-yellow-50 text-yellow-900 border-yellow-200' }
  return { label: 'Stable', classes: 'bg-green-50 text-green-800 border-green-200' }
}

const fmt = (val: number | null | undefined): string =>
  val === null || val === undefined || Number.isNaN(val) ? '-' : val.toFixed(2)

export const ItemStatistics = ({ groups, blocksByGroup }: ItemStatisticsProps) => {
  const groupsWithData = groups.filter((g) => blocksByGroup[g.key] !== undefined)
  // The pipeline emits a block for every group in one run, so a partial set
  // means a broken run, not a pending one: surface it with the sentinel.
  const missingGroups =
    groupsWithData.length > 0 ? groups.filter((g) => blocksByGroup[g.key] === undefined) : []

  return (
    <section className="mb-12 text-gray-800" aria-labelledby="per-item-statistics">
      <h2 id="per-item-statistics" className={H2_CLASSES}>
        Per-Item Statistics
      </h2>
      <p className={PARAGRAPH_CLASSES}>
        Mean, standard deviation, and number of scored responses (n) for every Barrier, Readiness,
        and Maturity item, computed separately for each result group. &ldquo;Don&rsquo;t Know&rdquo;
        and blank answers are excluded, so n can differ between items. The last column is the spread
        of the item mean across groups (highest minus lowest). Items marked <strong>Notable</strong>{' '}
        shift by {DELTA_NOTABLE.toFixed(2)} scale points or more depending on which cleaning rules
        are applied; <strong>Minor</strong> marks a spread of {DELTA_MINOR.toFixed(2)} to{' '}
        {DELTA_NOTABLE.toFixed(2)}.
      </p>

      {groupsWithData.length === 0 ? (
        <p className="text-sm text-gray-600 italic bg-gray-50 border border-gray-200 rounded p-4">
          Per-item statistics will appear here after the next daily analysis run.
        </p>
      ) : (
        <>
          {missingGroups.length > 0 && (
            <p className="text-sm text-red-600 font-medium mb-4">
              {DATA_UNAVAILABLE} Per-item statistics missing for{' '}
              {missingGroups.map((g) => g.label).join(', ')}. Check the daily pipeline workflow.
            </p>
          )}
          {CONSTRUCTS.map((construct) => {
            const itemOrder: ItemDescriptive[] = []
            const seen = new Set<string>()
            for (const g of groupsWithData) {
              for (const it of blocksByGroup[g.key]?.[construct.key] ?? []) {
                if (!seen.has(it.item)) {
                  seen.add(it.item)
                  itemOrder.push(it)
                }
              }
            }
            if (itemOrder.length === 0) return null

            const lookup = new Map<string, Map<string, ItemDescriptive>>(
              groupsWithData.map((g) => [
                g.key,
                new Map((blocksByGroup[g.key]?.[construct.key] ?? []).map((it) => [it.item, it])),
              ])
            )

            return (
              <div key={construct.key} className="mb-8">
                <h3 className={H3_CLASSES}>
                  {construct.label} ({itemOrder.length} items)
                </h3>
                <p className="text-xs text-gray-600 mb-2">Scale: {construct.scale}.</p>
                <div className="overflow-x-auto">
                  <table className="w-full text-xs border-collapse bg-white/70 rounded">
                    <caption className="sr-only">
                      {construct.label} item means, standard deviations, and n by result group
                    </caption>
                    <thead>
                      <tr className="border-b border-gray-300">
                        <th
                          scope="col"
                          className="py-1.5 px-2 text-left font-semibold min-w-[14rem]"
                        >
                          Item
                        </th>
                        {groupsWithData.map((g) => (
                          <th
                            key={g.key}
                            scope="col"
                            className="py-1.5 px-2 text-right font-semibold whitespace-nowrap"
                          >
                            {g.label}
                            <span className="block font-normal text-gray-500">M (SD), n</span>
                          </th>
                        ))}
                        <th scope="col" className="py-1.5 px-2 text-right font-semibold">
                          Spread
                        </th>
                      </tr>
                    </thead>
                    <tbody>
                      {itemOrder.map((item) => {
                        const cells = groupsWithData.map((g) => lookup.get(g.key)?.get(item.item))
                        const delta = computeDelta(cells.map((c) => c?.mean))
                        const band = deltaBand(delta)
                        return (
                          <tr key={item.item} className="border-b border-gray-200 align-top">
                            <th scope="row" className="py-1.5 px-2 text-left font-normal">
                              <span className="font-semibold mr-1">{item.item}</span>
                              {item.text}
                            </th>
                            {groupsWithData.map((g, i) => {
                              const c = cells[i]
                              return (
                                <td
                                  key={g.key}
                                  className="py-1.5 px-2 text-right font-mono whitespace-nowrap"
                                >
                                  {c && c.mean !== null ? (
                                    <>
                                      {fmt(c.mean)}{' '}
                                      <span className="text-gray-500">({fmt(c.sd)})</span>
                                      <span className="block text-gray-500">n={c.n}</span>
                                    </>
                                  ) : (
                                    '-'
                                  )}
                                </td>
                              )
                            })}
                            <td className="py-1.5 px-2 text-right whitespace-nowrap">
                              {band ? (
                                <>
                                  <span className="font-mono">{fmt(delta)}</span>
                                  <span
                                    className={`block mt-0.5 ml-auto w-fit text-[10px] font-semibold border rounded px-1 ${band.classes}`}
                                  >
                                    {band.label}
                                  </span>
                                </>
                              ) : (
                                '-'
                              )}
                            </td>
                          </tr>
                        )
                      })}
                    </tbody>
                  </table>
                </div>
              </div>
            )
          })}
        </>
      )}
    </section>
  )
}
