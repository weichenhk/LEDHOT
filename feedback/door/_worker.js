// workers.dev is blocked in mainland China and pages.dev mostly is not, so readers reach the Worker through here.
export default { fetch: (request, env) => env.NOTES.fetch(request) };
