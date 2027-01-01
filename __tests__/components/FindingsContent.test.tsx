/**
 * Unit tests for FindingsContent variant-specific branching.
 *
 * Verify live and CRP variants render the right headings, group counts,
 * tech-vs-nontech labels, related links, and back-link targets. Their
 * purpose is to catch drift between the two variants that the
 * shared-component refactor is meant to prevent.
 */

import React from 'react'
import { render, screen, within } from '@testing-library/react'
import '@testing-library/jest-dom'
import { axe, toHaveNoViolations } from 'jest-axe'
import { FindingsContent, type FindingsData } from '@/components/results/findings/FindingsContent'

expect.extend(toHaveNoViolations)

jest.mock('@/components/last-updated', () => ({
  __esModule: true,
  default: ({ utcTimestamp }: { utcTimestamp?: string | null }) => (
    <p data-testid="last-updated">Last updated: {utcTimestamp ?? '-'}</p>
  ),
}))

jest.mock('@/components/effect-size-chart', () => ({
  __esModule: true,
  default: ({
    data,
  }: {
    data: { construct: string; ci_lower: number | null; ci_upper: number | null }[]
  }) => (
    <div
      data-testid="effect-size-chart"
      data-count={data.length}
      data-payload={JSON.stringify(data)}
    />
  ),
}))

jest.mock('@/components/results/findings/InferentialExtensions', () => ({
  InferentialExtensions: () => <div data-testid="inferential-extensions" />,
}))

jest.mock('@/lib/results/buildInferentialExtensionsProps', () => ({
  buildInferentialExtensionsProps: () => ({}),
}))

const SAMPLE_DETAIL = {
  effect_sizes: {
    tech_vs_nontech: {
      tech_n: 25,
      nontech_n: 88,
      constructs: {
        barriers: {
          tech_mean: 2.85,
          nontech_mean: 2.86,
          d: -0.02,
          d_ci_lower: -0.51,
          d_ci_upper: 0.49,
        },
        readiness: {
          tech_mean: 3.32,
          nontech_mean: 2.95,
          d: 0.67,
          d_ci_lower: 0.21,
          d_ci_upper: 1.17,
        },
      },
    },
    large_vs_small: {
      large_n: 12,
      small_medium_n: 101,
      constructs: {
        barriers: {
          large_mean: 2.7,
          small_medium_mean: 2.9,
          d: -0.3,
          d_ci_lower: -0.9,
          d_ci_upper: 0.3,
        },
      },
    },
  },
  cross_tabs: {
    by_role: [
      {
        group: 'CIO',
        n: 25,
        barrier_mean: 2.85,
        readiness_mean: 3.32,
        maturity_mean: 3.24,
      },
    ],
    by_org_size: [
      {
        group: '5000+',
        n: 12,
        barrier_mean: 2.7,
        readiness_mean: 3.5,
        maturity_mean: 3.6,
      },
    ],
  },
  inferential: {
    t_tests_tech_vs_nontech: {
      tech_n: 25,
      nontech_n: 88,
      constructs: {
        barriers: { t: -0.07, df: 100, p: 0.94, sig: false },
        readiness: { t: 2.81, df: 80, p: 0.006, sig: true },
      },
    },
    anova_by_role: {
      groups: ['CIO', 'CTO', 'Other'],
      group_ns: [25, 30, 58],
      constructs: {
        barriers: { f: 1.2, df_between: 2, df_within: 110, p: 0.31, sig: false },
      },
    },
  },
}

const MOCK_DATA: FindingsData = {
  last_updated: '2026-04-04T09:00:00Z',
  samples: [
    { key: 'conservative_clean', label: 'Conservative Clean', n: 113 },
    { key: 'flexible_clean', label: 'Flexible Clean', n: 165 },
    { key: 'prolific_accepted', label: 'Prolific Accepted', n: 200 },
    { key: 'v2_finished', label: 'All V2 Finished', n: 332 },
    { key: 'v2_all', label: 'All V2', n: 390 },
  ],
  sample_details: {
    conservative_clean: SAMPLE_DETAIL,
    flexible_clean: SAMPLE_DETAIL,
    prolific_accepted: SAMPLE_DETAIL,
    v2_finished: SAMPLE_DETAIL,
  },
}

describe('FindingsContent — live variant', () => {
  beforeEach(() => {
    render(<FindingsContent variant="live" data={MOCK_DATA} validationData={{}} />)
  })

  it('renders "Key Findings" heading without CRP prefix', () => {
    expect(screen.getByRole('heading', { level: 1, name: /^Key Findings$/i })).toBeInTheDocument()
  })

  it('renders LastUpdated component (not a static published badge)', () => {
    expect(screen.getByTestId('last-updated')).toBeInTheDocument()
    expect(screen.queryByText(/Published: April 2026/i)).not.toBeInTheDocument()
  })

  it('mentions "four" primary result groups in the intro', () => {
    expect(screen.getByText(/each of the four/i)).toBeInTheDocument()
  })

  it('renders the live tech-vs-nontech heading with CIO/CTO callout', () => {
    expect(screen.getAllByText(/Technical \(CIO\/CTO\) vs Non-Technical/i).length).toBeGreaterThan(
      0
    )
  })

  it('renders all four group sections in the Effect Sizes block', () => {
    // Each group renders an H3 with its label
    expect(screen.getAllByText(/Conservative Clean \(N=113\)/).length).toBeGreaterThan(0)
    expect(screen.getAllByText(/Flexible Clean \(N=165\)/).length).toBeGreaterThan(0)
    expect(screen.getAllByText(/Prolific Accepted \(N=200\)/).length).toBeGreaterThan(0)
    expect(screen.getAllByText(/All V2 Finished \(N=332\)/).length).toBeGreaterThan(0)
  })

  it('renders dataset-comparison link in the Related list', () => {
    expect(screen.getByRole('link', { name: /^Dataset Comparison$/ })).toHaveAttribute(
      'href',
      '/results/dataset-comparison'
    )
  })

  it('back link points to /results', () => {
    expect(screen.getByRole('link', { name: /Back to Results Overview/ })).toHaveAttribute(
      'href',
      '/results'
    )
  })

  it('Completed Analyses links point to live track (/results/validation, /results/factor-analysis)', () => {
    expect(screen.getByRole('link', { name: /Regression Models/ })).toHaveAttribute(
      'href',
      '/results/validation'
    )
    expect(screen.getByRole('link', { name: /Factor Analysis results/i })).toHaveAttribute(
      'href',
      '/results/factor-analysis'
    )
  })
})

describe('FindingsContent — crp variant', () => {
  beforeEach(() => {
    render(<FindingsContent variant="crp" data={MOCK_DATA} validationData={{}} />)
  })

  it('renders "CRP 2026: Key Findings" heading', () => {
    expect(
      screen.getByRole('heading', { level: 1, name: /CRP 2026: Key Findings/i })
    ).toBeInTheDocument()
  })

  it('renders a static "Published" badge instead of LastUpdated', () => {
    expect(screen.getByText(/Published: April 2026/i)).toBeInTheDocument()
    expect(screen.queryByTestId('last-updated')).not.toBeInTheDocument()
  })

  it('mentions "three" CRP sample definitions in the intro', () => {
    expect(screen.getByText(/each of the three CRP sample definitions/i)).toBeInTheDocument()
  })

  it('renders the simpler tech-vs-nontech heading without CIO/CTO callout', () => {
    expect(screen.getAllByText(/Technical vs Non-Technical/i).length).toBeGreaterThan(0)
    expect(screen.queryByText(/Technical \(CIO\/CTO\) vs Non-Technical/i)).not.toBeInTheDocument()
  })

  it('renders only the three CRP groups in Effect Sizes (not All V2 Finished)', () => {
    expect(screen.getAllByText(/Conservative Clean \(N=113\)/).length).toBeGreaterThan(0)
    expect(screen.getAllByText(/Flexible Clean \(N=165\)/).length).toBeGreaterThan(0)
    expect(screen.getAllByText(/Prolific Accepted \(N=200\)/).length).toBeGreaterThan(0)
    expect(screen.queryByText(/All V2 Finished \(N=/)).not.toBeInTheDocument()
  })

  it('renders Data Quality Pipeline link instead of Dataset Comparison', () => {
    expect(screen.getByRole('link', { name: /^Data Quality Pipeline$/ })).toHaveAttribute(
      'href',
      '/results/crp-2026/data-quality'
    )
    expect(screen.queryByRole('link', { name: /^Dataset Comparison$/ })).not.toBeInTheDocument()
  })

  it('back link points to /results/crp-2026', () => {
    expect(screen.getByRole('link', { name: /Back to CRP 2026 Overview/ })).toHaveAttribute(
      'href',
      '/results/crp-2026'
    )
  })

  it('Completed Analyses links point to crp-2026 track', () => {
    expect(screen.getByRole('link', { name: /Regression Models/ })).toHaveAttribute(
      'href',
      '/results/crp-2026/validation'
    )
    expect(screen.getByRole('link', { name: /Factor Analysis results/i })).toHaveAttribute(
      'href',
      '/results/crp-2026/factor-analysis'
    )
  })
})

describe('FindingsContent — accessibility', () => {
  it('live variant has no axe violations', async () => {
    const { container } = render(
      <FindingsContent variant="live" data={MOCK_DATA} validationData={{}} />
    )
    const results = await axe(container)
    expect(results).toHaveNoViolations()
  })

  it('crp variant has no axe violations', async () => {
    const { container } = render(
      <FindingsContent variant="crp" data={MOCK_DATA} validationData={{}} />
    )
    const results = await axe(container)
    expect(results).toHaveNoViolations()
  })

  it('column headers use scope="col"', () => {
    const { container } = render(
      <FindingsContent variant="live" data={MOCK_DATA} validationData={{}} />
    )
    expect(container.querySelectorAll('th[scope="col"]').length).toBeGreaterThan(0)
  })

  it('row labels use scope="row"', () => {
    const { container } = render(
      <FindingsContent variant="live" data={MOCK_DATA} validationData={{}} />
    )
    expect(container.querySelectorAll('th[scope="row"]').length).toBeGreaterThan(0)
  })
})

describe('FindingsContent — effect-size CI mapping (regression)', () => {
  it('forwards d_ci_lower/d_ci_upper from JSON to EffectSizeChart as ci_lower/ci_upper', () => {
    // Pre-refactor, the live page read `vals.ci_lower`/`vals.ci_upper`
    // from a stale interface — those keys don't exist on the pipeline
    // JSON (which uses `d_ci_lower`/`d_ci_upper`), so CI bounds were
    // silently dropped before reaching the chart. Verify the shared
    // component forwards the correct keys.
    render(<FindingsContent variant="live" data={MOCK_DATA} validationData={{}} />)
    const charts = screen.getAllByTestId('effect-size-chart')
    expect(charts.length).toBeGreaterThan(0)

    // Read back the data prop from the first chart and assert it carries
    // the CI bounds derived from d_ci_lower/d_ci_upper in MOCK_DATA.
    const firstChartPayload = charts[0].getAttribute('data-payload') ?? '[]'
    const items: { construct: string; ci_lower: number | null; ci_upper: number | null }[] =
      JSON.parse(firstChartPayload)
    expect(items.length).toBeGreaterThan(0)

    const barriers = items.find((item) => item.construct === 'barriers')
    expect(barriers).toBeDefined()
    // MOCK_DATA.tech_vs_nontech.constructs.barriers has d_ci_lower=-0.51, d_ci_upper=0.49
    expect(barriers?.ci_lower).toBe(-0.51)
    expect(barriers?.ci_upper).toBe(0.49)

    const readiness = items.find((item) => item.construct === 'readiness')
    expect(readiness?.ci_lower).toBe(0.21)
    expect(readiness?.ci_upper).toBe(1.17)
  })

  it('forwards d_ci_lower/d_ci_upper for the crp variant too', () => {
    render(<FindingsContent variant="crp" data={MOCK_DATA} validationData={{}} />)
    const charts = screen.getAllByTestId('effect-size-chart')
    const firstChartPayload = charts[0].getAttribute('data-payload') ?? '[]'
    const items: { construct: string; ci_lower: number | null; ci_upper: number | null }[] =
      JSON.parse(firstChartPayload)
    const barriers = items.find((item) => item.construct === 'barriers')
    expect(barriers?.ci_lower).toBe(-0.51)
    expect(barriers?.ci_upper).toBe(0.49)
  })
})

describe('FindingsContent — empty / DATA_UNAVAILABLE', () => {
  it('renders DATA_UNAVAILABLE message when sample details are missing', () => {
    const emptyData: FindingsData = {
      ...MOCK_DATA,
      sample_details: {},
    }
    render(<FindingsContent variant="live" data={emptyData} validationData={{}} />)
    expect(screen.getAllByText(/Effect size data missing/).length).toBeGreaterThan(0)
    expect(screen.getAllByText(/Cross-tabulation data missing/).length).toBeGreaterThan(0)
    expect(screen.getAllByText(/Inferential statistics missing/).length).toBeGreaterThan(0)
  })
})

describe('FindingsContent — per-item statistics', () => {
  const ITEMS = {
    barriers: [{ item: 'B1', text: 'Resistance to change.', mean: 3.06, sd: 1.26, n: 197 }],
    readiness: [],
    maturity: [],
  }
  const withItems = (keys: string[]): FindingsData => ({
    ...MOCK_DATA,
    sample_details: Object.fromEntries(
      Object.entries(MOCK_DATA.sample_details ?? {}).map(([k, v]) => [
        k,
        keys.includes(k) ? { ...v, item_descriptives: ITEMS } : v,
      ])
    ),
  })

  it('shows a pending note when the pipeline has not emitted item stats yet', () => {
    render(<FindingsContent variant="live" data={MOCK_DATA} validationData={{}} />)
    expect(screen.getByRole('heading', { name: 'Per-Item Statistics' })).toBeInTheDocument()
    expect(screen.getByText(/after the next daily analysis run/)).toBeInTheDocument()
  })

  it('live variant shows one column per primary group (four)', () => {
    render(
      <FindingsContent
        variant="live"
        data={withItems([
          'conservative_clean',
          'flexible_clean',
          'prolific_accepted',
          'v2_finished',
        ])}
        validationData={{}}
      />
    )
    const row = screen.getByRole('row', { name: /B1 Resistance to change/ })
    expect(within(row).getAllByText('n=197')).toHaveLength(4)
  })

  it('crp variant shows only the three CRP groups', () => {
    render(
      <FindingsContent
        variant="crp"
        data={withItems([
          'conservative_clean',
          'flexible_clean',
          'prolific_accepted',
          'v2_finished',
        ])}
        validationData={{}}
      />
    )
    const row = screen.getByRole('row', { name: /B1 Resistance to change/ })
    expect(within(row).getAllByText('n=197')).toHaveLength(3)
  })
})
