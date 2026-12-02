'use client';

import { useEffect } from 'react';
import { captureLandingAttribution, decorateLink } from '@/lib/attribution';

const EVENTS = ['click', 'auxclick', 'contextmenu'] as const;

/**
 * Keeps where the visit came from (first page of the tab's session) and puts
 * it on links to the app's sign-up and on the end-of-guide box right before
 * they are followed. Renders nothing. See lib/attribution.ts.
 */
export function Attribution() {
  useEffect(() => {
    captureLandingAttribution();
    for (const type of EVENTS) document.addEventListener(type, decorateLink, true);
    return () => {
      for (const type of EVENTS) document.removeEventListener(type, decorateLink, true);
    };
  }, []);
  return null;
}
