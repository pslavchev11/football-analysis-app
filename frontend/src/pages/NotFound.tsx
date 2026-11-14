import { Link } from 'react-router'
import { PageHeader } from '../components/shell/PageHeader'
import { EmptyState } from '../components/ui/EmptyState'

export default function NotFound() {
  return (
    <>
      <PageHeader title="Not found" />
      <EmptyState
        message="There is no page at this address."
        action={
          <Link to="/" className="text-accent underline underline-offset-2">
            Go to opponents
          </Link>
        }
      />
    </>
  )
}
