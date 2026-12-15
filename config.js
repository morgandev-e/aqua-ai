// The ONE place to point the public site (GitHub Pages) at Aqua Core's API on Render.
// While apiBase is null the site is "not live": it makes NO API calls and never sends a code anywhere.
// When the Render service is live, set it to the exact https:// address Render shows for the service.
// No secrets go here: this file is public.
window.AQUA_CONFIG = { apiBase: "https://aqua-ai-013s.onrender.com" };
