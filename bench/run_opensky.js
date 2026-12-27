// Opensky's own headless session, source unchanged, set to what its desktop app calls "Ask before: Never".
// The command line has no such setting: every click counts as reviewed and stops as soon as the pointer's own hover highlight changes the picture. So "needs review" is answered with no, as the app does in that mode.
const [src, task] = process.argv.slice(2);
require(src + "/app/controls/guard.js").needsReview = () => false;
const { createSession, selectProvider } = require(src + "/app/headless/cli.js");
const s = createSession({ provider: selectProvider({ provider: "custom", model: "qwen3.8-27b" }), emit: (e) => console.log(JSON.stringify(e)), approve: async () => {}, remote: async () => true });
s.run(task).then(async (r) => { await s.close(); process.exit(r.ok ? 0 : 1); });
