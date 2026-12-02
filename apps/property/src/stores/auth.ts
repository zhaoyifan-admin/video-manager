import { defineStore } from 'pinia'
import { ref } from 'vue'
import type { CurrentUser } from '@video-manager/shared'
import { fetchCurrentUser } from '../api'

export const useAuthStore = defineStore('property-auth', () => {
  const user = ref<CurrentUser | null>(null)
  const loaded = ref(false)

  const ensureLoaded = async (force = false): Promise<CurrentUser | null> => {
    if (loaded.value && !force) return user.value
    try {
      user.value = await fetchCurrentUser()
    } catch {
      user.value = null
    }
    loaded.value = true
    return user.value
  }

  const resetAuth = (): void => {
    user.value = null
    loaded.value = false
  }

  return { user, loaded, ensureLoaded, resetAuth }
})
