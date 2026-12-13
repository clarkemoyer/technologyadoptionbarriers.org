/**
 * Unit tests for the Per-Item Statistics section on the findings pages.
 */

import React from 'react'
import { render, screen, within } from '@testing-library/react'
import '@testing-library/jest-dom'
import { axe, toHaveNoViolations } from 'jest-axe'
import {
  ItemStatistics,
  computeDelta,
  deltaBand,
  type ItemDescriptivesBlock,
} from '@/components/results/findings/ItemStatistics'
import { DATA_UNAVAILABLE } from '@/lib/sentinelMarker'

expect.extend(toHaveNoViolations)

const GROUPS = [
  { key: 'conservative_clean', label: 'Conservative Clean' },
  { key: 'prolific_accepted', label: 'Prolific Accepted' },
]

const block = (b1Mean: number, r1Mean: number | null, n: number): ItemDescriptivesBlock => ({
  barriers: [
    { item: 'B1', text: 'Resistance to change.', mean: b1Mean, sd: 1.1, n },
    { item: 'B2', text: 'Lack of leadership support.', mean: 2.5, sd: 1.0, n },
  ],
  readiness: [
    {
      item: 'R1',
      text: 'Formal digital strategy',
      mean: r1Mean,
      sd: r1Mean === null ? null : 0.9,
      n: r1Mean === null ? 0 : n,
    },
  ],
  maturity: [{ item: 'M1', text: 'IT Investment & Value Mgmt', mean: 3.0, sd: 0.8, n }],
})

describe('computeDelta / deltaBand', () => {
  it('returns max minus min over numeric means', () => {
    expect(computeDelta([3.1, 2.9, null, 3.0])).toBeCloseTo(0.2, 5)
  })

  it('returns null with fewer than two numeric means', () => {
    expect(computeDelta([3.1, null, undefined])).toBeNull()
  })

  it('bands spreads as Stable, Minor, Notable', () => {
    expect(deltaBand(0.05)?.label).toBe('Stable')
    expect(deltaBand(0.1)?.label).toBe('Minor')
    expect(deltaBand(0.25)?.label).toBe('Notable')
    expect(deltaBand(null)).toBeNull()
  })
})

describe('ItemStatistics', () => {
  it('renders a table per construct with per-group stats and spread', () => {
    render(
      <ItemStatistics
        groups={GROUPS}
        blocksByGroup={{
          conservative_clean: block(3.3, 3.0, 150),
          prolific_accepted: block(3.0, 3.05, 490),
        }}
      />
    )

    expect(screen.getByRole('heading', { name: 'Per-Item Statistics' })).toBeInTheDocument()
    expect(screen.getAllByRole('table')).toHaveLength(3)

    const b1Row = screen.getByRole('row', { name: /B1 Resistance to change/ })
    expect(within(b1Row).getByText('n=150')).toBeInTheDocument()
    expect(within(b1Row).getByText('n=490')).toBeInTheDocument()
    expect(within(b1Row).getByText('0.30')).toBeInTheDocument()
    expect(within(b1Row).getByText('Notable')).toBeInTheDocument()

    const b2Row = screen.getByRole('row', { name: /B2 Lack of leadership/ })
    expect(within(b2Row).getByText('Stable')).toBeInTheDocument()
  })

  it('shows a dash for an item with no scored responses', () => {
    render(
      <ItemStatistics
        groups={GROUPS}
        blocksByGroup={{
          conservative_clean: block(3.3, null, 150),
          prolific_accepted: block(3.0, 3.05, 490),
        }}
      />
    )
    const r1Row = screen.getByRole('row', { name: /R1 Formal digital strategy/ })
    // One group has no mean, so the spread cannot be computed.
    expect(within(r1Row).getAllByText('-')).toHaveLength(2)
  })

  it('shows a pending note, not the sentinel, when no group has data yet', () => {
    render(<ItemStatistics groups={GROUPS} blocksByGroup={{}} />)
    expect(screen.getByText(/after the next daily analysis run/)).toBeInTheDocument()
    expect(screen.queryByText(new RegExp(DATA_UNAVAILABLE.replace(/[[\]]/g, '\\$&')))).toBeNull()
    expect(screen.queryByRole('table')).toBeNull()
  })

  it('shows the pipeline sentinel when only some groups have data', () => {
    render(
      <ItemStatistics
        groups={GROUPS}
        blocksByGroup={{ prolific_accepted: block(3.0, 3.05, 490) }}
      />
    )
    expect(
      screen.getByText(/Per-item statistics missing for Conservative Clean/)
    ).toHaveTextContent(DATA_UNAVAILABLE)
  })

  it('has no accessibility violations', async () => {
    const { container } = render(
      <ItemStatistics
        groups={GROUPS}
        blocksByGroup={{
          conservative_clean: block(3.3, 3.0, 150),
          prolific_accepted: block(3.0, 3.05, 490),
        }}
      />
    )
    expect(await axe(container)).toHaveNoViolations()
  })
})
