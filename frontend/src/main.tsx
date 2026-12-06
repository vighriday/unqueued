import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';
import App from './App';
import './index.css';

// A tab opened before a redeploy asks for page chunks that no longer exist; reload once to pick up the new build.
window.addEventListener('vite:preloadError', (event) => {
  try {
    if (sessionStorage.getItem('unqueued-chunk-reload')) return;
    sessionStorage.setItem('unqueued-chunk-reload', '1');
  } catch {
    return;
  }
  event.preventDefault();
  window.location.reload();
});
window.addEventListener('load', () => {
  // Clear the guard once a build loads cleanly, so the next redeploy can recover too.
  window.setTimeout(() => {
    try {
      sessionStorage.removeItem('unqueued-chunk-reload');
    } catch {
      /* storage unavailable */
    }
  }, 10_000);
});

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <App />
  </StrictMode>,
);
