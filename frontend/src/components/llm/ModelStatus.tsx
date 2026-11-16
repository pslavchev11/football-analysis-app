import { type LlmStatus, unavailableReason } from '../../lib/llm'
import { Tag } from '../ui/Tag'

type ModelStatusProps = {
  /** From `/api/llm/status`; undefined while it is being read. */
  status: LlmStatus | undefined
  /** The status request itself failed. */
  failed?: boolean
}

/**
 * Whether the language model can be used, in words. A model that is still loading its file says
 * so: reporting that as "off" makes people restart a server that was about to be ready.
 */
export function ModelStatus({ status, failed = false }: ModelStatusProps) {
  const reason = unavailableReason(status, failed)
  if (reason === null) {
    return (
      <span className="inline-flex min-w-0 items-center gap-2 text-sm text-ink-3">
        <Tag>Model ready</Tag>
        {status?.model && (
          <span title={status.model} className="max-w-64 truncate">
            {status.model}
          </span>
        )}
        {status?.local === false && <Tag tone="warn">Not local</Tag>}
      </span>
    )
  }
  return (
    <span role="status" className="inline-flex items-center gap-2 text-sm text-ink-2">
      {status?.state === 'loading' ? <Tag tone="warn">Model loading</Tag> : status?.state === 'down' && <Tag>Model off</Tag>}
      {reason}
    </span>
  )
}
