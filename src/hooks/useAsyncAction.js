import { useCallback, useState } from 'react';
import { useI18n } from './useI18n.js';
import { useToast } from './useToast.js';
import { errorToTranslationKey } from '../utils/errors.js';

/**
 * Executes an async UI action with a pending flag and centralized error
 * translation. Returns the action result, or null on failure.
 *
 * @returns {{ execute: (action: () => Promise<any>, successMessage?: string) => Promise<any>, pending: boolean }}
 */
export function useAsyncAction() {
  const [pending, setPending] = useState(false);
  const { t } = useI18n();
  const { notify } = useToast();

  const execute = useCallback(
    async (action, successMessage) => {
      setPending(true);
      try {
        const result = await action();
        if (successMessage) notify(successMessage, 'success');
        return result;
      } catch (error) {
        notify(t(errorToTranslationKey(error)), 'error');
        return null;
      } finally {
        setPending(false);
      }
    },
    [notify, t],
  );

  return { execute, pending };
}
