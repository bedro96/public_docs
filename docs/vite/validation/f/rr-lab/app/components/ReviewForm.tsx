import { Form, useActionData, useNavigation } from 'react-router'

// useActionState(serverAction) -> <Form method="post"> + useActionData()
export function ReviewForm() {
  const state = useActionData<{ ok: boolean; message: string }>()
  const pending = useNavigation().state !== 'idle'

  return (
    <Form method="post" data-testid="review-form">
      <h3>Add a review</h3>
      <p>
        <input name="author" placeholder="Your name" required />{' '}
        <select name="stars" defaultValue="5" aria-label="Stars">
          {[5, 4, 3, 2, 1].map((n) => (
            <option key={n} value={n}>
              {n} ★
            </option>
          ))}
        </select>
      </p>
      <p>
        <textarea name="text" placeholder="What did you think?" rows={3} cols={50} required />
      </p>
      <button type="submit" disabled={pending} data-testid="review-submit">
        {pending ? 'Saving...' : 'Submit review'}
      </button>
      {state?.message && (
        <p role="status" data-testid="review-status">
          {state.message}
        </p>
      )}
    </Form>
  )
}
