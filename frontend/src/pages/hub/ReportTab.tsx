import { Printer } from '@phosphor-icons/react'
import { useReport } from '../../api/queries'
import { QueryError } from '../../components/hub/QueryError'
import { Button } from '../../components/ui/Button'
import { SkeletonRows } from '../../components/ui/Skeleton'
import { useHub } from './context'

/** The deterministic report: the findings' implications arranged by section, each with its IDs. */
export default function ReportTab() {
  const { teamId, cid, sid, sample } = useHub()
  const report = useReport(teamId, cid, sid, sample)
  if (report.error) return <QueryError error={report.error} onRetry={() => void report.refetch()} />
  if (!report.data) return <SkeletonRows count={12} />

  return (
    <article className="report max-w-3xl px-4 py-4">
      <div className="mb-2 flex justify-end print:hidden">
        <Button size="sm" onClick={() => window.print()}>
          <Printer size={16} aria-hidden />
          Print
        </Button>
      </div>
      {report.data.sections.map((section) => (
        <section key={section.key} className="mb-6 break-inside-avoid">
          <h2 className="display mb-2 border-b border-line pb-1 text-xl">{section.title}</h2>
          <ul className="flex flex-col gap-1.5">
            {section.lines.map((line, i) => (
              <li key={i} className="text-base">
                {line.text}
                {line.finding_ids.length > 0 && (
                  <span className="num ml-2 text-xs text-ink-3">{line.finding_ids.join(' ')}</span>
                )}
              </li>
            ))}
          </ul>
        </section>
      ))}
    </article>
  )
}
