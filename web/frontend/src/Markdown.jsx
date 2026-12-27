import React from 'react'
import ReactMarkdown from 'react-markdown'
import remarkGfm from 'remark-gfm'
const evidenceHref = (href) =>
  href?.startsWith('?')
    ? 'http://127.0.0.1:8502/' + href
    : href?.replace(/^http:\/\/(127\.0\.0\.1|localhost):8501\/\?/, 'http://127.0.0.1:8502/?')
export default function Markdown({ children }) {
  return (
    <ReactMarkdown
      remarkPlugins={[remarkGfm]}
      components={{
        img: ({ alt }) => <em>{alt}</em>,
        a: ({ href, children }) => (
          <a href={evidenceHref(href)} target="_blank" rel="noreferrer">
            {children}
          </a>
        ),
      }}
    >
      {children || ''}
    </ReactMarkdown>
  )
}
