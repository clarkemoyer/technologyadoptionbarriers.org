import React from 'react'

/**
 * Builds the resolver URL for a DOI. Each path segment is percent-encoded so
 * legacy SICI-style DOIs (which contain characters such as `<`, `>` and `;`)
 * still produce a valid href. The bare DOI is kept for display.
 */
function bareDoi(doi: string): string {
  return doi
    .trim()
    .replace(/^https?:\/\/(dx\.)?doi\.org\//i, '')
    .replace(/^doi:\s*/i, '')
}

export function doiToUrl(doi: string): string {
  return `https://doi.org/${bareDoi(doi).split('/').map(encodeURIComponent).join('/')}`
}

function displayDoi(doi: string): string {
  return `https://doi.org/${bareDoi(doi)}`
}

export interface CitationProps {
  /** DOI, with or without a `https://doi.org/` or `doi:` prefix. Preferred over `url`. */
  doi?: string
  /** Stable URL for sources without a DOI (standards, vendor frameworks, reports). */
  url?: string
  /** Optional link text. Defaults to the full DOI or URL, per APA 7. */
  label?: string
}

/**
 * Renders the DOI or URL link at the end of an APA reference-list entry,
 * styled to match the existing Branch 1 references. Uses the DOI when one is
 * given, falls back to the URL, and renders nothing when neither is set.
 *
 * Usage inside a reference `<li>`:
 *   Author, A. (2020). Title. <em>Journal</em>, 1(2), 3-4.<Citation doi="10.1234/abc" />
 */
const Citation: React.FC<CitationProps> = ({ doi, url, label }) => {
  const trimmedDoi = doi?.trim()
  const trimmedUrl = url?.trim()

  let href: string
  let text: string
  if (trimmedDoi) {
    href = doiToUrl(trimmedDoi)
    text = label ?? displayDoi(trimmedDoi)
  } else if (trimmedUrl) {
    href = trimmedUrl
    text = label ?? trimmedUrl
  } else {
    return null
  }

  return (
    <>
      {' '}
      <a
        href={href}
        target="_blank"
        rel="noopener noreferrer"
        className="text-blue-600 hover:underline break-words"
      >
        {text}
        <span className="sr-only"> (opens in a new tab)</span>
      </a>
    </>
  )
}

export default Citation
