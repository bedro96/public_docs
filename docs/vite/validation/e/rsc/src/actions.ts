'use server'

import { addReview } from './data.ts'

export async function submitReview(formData: FormData) {
  await addReview(String(formData.get('id')), String(formData.get('text')))
}
