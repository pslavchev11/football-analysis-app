import { PageHeader } from '../components/shell/PageHeader'
import { EmptyState } from '../components/ui/EmptyState'

/** Stands in for a screen that a later plan builds. */
export default function Placeholder({ title, message }: { title: string; message: string }) {
  return (
    <>
      <PageHeader title={title} />
      <EmptyState message={message} />
    </>
  )
}
