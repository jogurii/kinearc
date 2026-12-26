import fs from "node:fs";

const wait = (ms) => new Promise((r) => setTimeout(r, ms));

/**
 * Remove a folder and make sure it stays gone. Browser child processes can hold files or write new ones for a moment
 * after the main process has exited, so one successful removal is not enough.
 */
export async function removeDirWithRetries(dirPath, { timeoutMs = 10_000, quietMs = 250 } = {}) {
  const until = Date.now() + timeoutMs;
  let lastError = null;
  do {
    try {
      fs.rmSync(dirPath, { recursive: true, force: true });
      lastError = null;
    } catch (err) {
      lastError = err;
    }
    await wait(quietMs);
    if (!fs.existsSync(dirPath)) return true;
  } while (Date.now() < until);
  console.error(`[kinearc] Could not remove the temporary folder ${dirPath}${lastError ? ` (${lastError.code})` : ""}. You can delete it by hand.`);
  return false;
}
