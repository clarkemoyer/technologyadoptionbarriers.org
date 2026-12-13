import React from 'react'
import { render, screen } from '@testing-library/react'
import '@testing-library/jest-dom'
import { axe, toHaveNoViolations } from 'jest-axe'
import Citation, { doiToUrl } from '../../../src/components/ui/citation'

expect.extend(toHaveNoViolations)

describe('Citation', () => {
  it('renders a doi.org link from a bare DOI', () => {
    render(<Citation doi="10.1287/mnsc.36.2.123" />)
    const link = screen.getByRole('link', {
      name: /https:\/\/doi\.org\/10\.1287\/mnsc\.36\.2\.123/,
    })
    expect(link).toHaveAttribute('href', 'https://doi.org/10.1287/mnsc.36.2.123')
    expect(link).toHaveAttribute('target', '_blank')
    expect(link).toHaveAttribute('rel', 'noopener noreferrer')
  })

  it('strips an existing doi.org or doi: prefix', () => {
    expect(doiToUrl('https://doi.org/10.2307/30036540')).toBe('https://doi.org/10.2307/30036540')
    expect(doiToUrl('https://dx.doi.org/10.2307/30036540')).toBe('https://doi.org/10.2307/30036540')
    expect(doiToUrl('doi: 10.2307/30036540')).toBe('https://doi.org/10.2307/30036540')
  })

  it('percent-encodes SICI-style DOIs in the href but shows them unencoded', () => {
    const doi = '10.1002/(SICI)1097-0266(199708)18:7<509::AID-SMJ882>3.0.CO;2-Z'
    render(<Citation doi={doi} />)
    const link = screen.getByRole('link')
    expect(link).toHaveAttribute(
      'href',
      'https://doi.org/10.1002/(SICI)1097-0266(199708)18%3A7%3C509%3A%3AAID-SMJ882%3E3.0.CO%3B2-Z'
    )
    expect(link).toHaveTextContent(`https://doi.org/${doi}`)
  })

  it('prefers the DOI when both DOI and URL are given', () => {
    render(
      <Citation
        doi="10.6028/NIST.AI.100-1"
        url="https://www.nist.gov/itl/ai-risk-management-framework"
      />
    )
    expect(screen.getByRole('link')).toHaveAttribute(
      'href',
      'https://doi.org/10.6028/NIST.AI.100-1'
    )
  })

  it('falls back to the URL when no DOI is given', () => {
    render(<Citation url="https://www.iso.org/standard/27001" />)
    expect(screen.getByRole('link')).toHaveAttribute('href', 'https://www.iso.org/standard/27001')
    expect(screen.getByRole('link')).toHaveTextContent('https://www.iso.org/standard/27001')
  })

  it('uses a custom label when provided', () => {
    render(<Citation url="https://www.iso.org/standard/27001" label="ISO 27001" />)
    expect(screen.getByRole('link', { name: /ISO 27001/ })).toBeInTheDocument()
  })

  it('renders nothing when neither DOI nor URL is given', () => {
    const { container } = render(<Citation />)
    expect(container).toBeEmptyDOMElement()
  })

  it('renders nothing for blank values', () => {
    const { container } = render(<Citation doi="  " url="" />)
    expect(container).toBeEmptyDOMElement()
  })

  it('tells screen reader users the link opens a new tab', () => {
    render(<Citation url="https://www.iso.org/standard/27001" />)
    expect(screen.getByRole('link', { name: /opens in a new tab/i })).toBeInTheDocument()
  })

  it('has no accessibility violations inside a reference list', async () => {
    const { container } = render(
      <ol>
        <li>
          Cooper, R. B., &amp; Zmud, R. W. (1990). Information technology implementation research.
          Management Science, 36(2), 123-139.
          <Citation doi="10.1287/mnsc.36.2.123" />
        </li>
        <li>
          ISO/IEC. (2022). ISO/IEC 27001:2022.
          <Citation url="https://www.iso.org/standard/27001" />
        </li>
      </ol>
    )
    expect(await axe(container)).toHaveNoViolations()
  })
})
