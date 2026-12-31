
(async () => {
  const { data } = await supabaseClient.auth.getSession();

  if (data.session) {
    await goToApp();
  }
})();

async function goToApp() {
  const session = await window.getAuthenticatedSession();

  if (!session) return;

  window.location.href =
    session.role === "customer"
      ? "/my-account"
      : "/dashboard";
}

// ------------------------------------
// Cloudflare Turnstile
// ------------------------------------

let loginTurnstileWidgetId = null;
let turnstileInitPromise = null;
let captchaToken = null;

async function waitForTurnstile() {
  for (let i = 0; i < 150; i++) {
    if (window.turnstile) return true;

    await new Promise(resolve => setTimeout(resolve, 100));
  }

  return false;
}

function initializeLoginTurnstile() {
  if (turnstileInitPromise) {
    return turnstileInitPromise;
  }

  turnstileInitPromise = (async () => {
    const ready = await waitForTurnstile();

    if (!ready) {
      throw new Error("Cloudflare verification failed to load.");
    }

    const container = document.getElementById("loginTurnstile");

    if (!container) {
      throw new Error("CAPTCHA container not found.");
    }

    loginTurnstileWidgetId = window.turnstile.render(
      container,
      {
        sitekey: container.dataset.sitekey,
        theme: "auto",

        // CAPTCHA successfully completed
        callback: function (token) {
          captchaToken = token;

          console.log("Turnstile verification completed.");
        },

        // CAPTCHA expired
        "expired-callback": function () {
          captchaToken = null;

          console.warn("Turnstile verification expired.");
        },

        // CAPTCHA error
        "error-callback": function (errorCode) {
          captchaToken = null;

          console.error(
            "Turnstile error:",
            errorCode
          );
        },

        // CAPTCHA timed out
        "timeout-callback": function () {
          captchaToken = null;

          console.warn("Turnstile verification timed out.");
        }
      }
    );

    return loginTurnstileWidgetId;
  })();

  return turnstileInitPromise;
}

// Initialize CAPTCHA
initializeLoginTurnstile().catch(console.error);

// ------------------------------------
// Login
// ------------------------------------

document
  .getElementById("loginForm")
  .addEventListener("submit", async function (e) {
    e.preventDefault();

    const errorBox = document.getElementById("loginError");
    const btn = document.getElementById("loginBtn");

    errorBox.style.display = "none";

    btn.disabled = true;
    btn.textContent = "Signing in…";

    const email = document.getElementById("email").value.trim();
    const password = document.getElementById("password").value;

    try {
      // Wait for widget initialization.
      await initializeLoginTurnstile();

      if (loginTurnstileWidgetId === null) {
        throw new Error("CAPTCHA has not initialized.");
      }

      // Use the token captured by the callback.
      if (!captchaToken) {
        throw new Error(
          "Please complete the security verification."
        );
      }

      // Verify that the token is still available.
      const currentToken =
        window.turnstile.getResponse(loginTurnstileWidgetId);

      if (!currentToken) {
        captchaToken = null;

        throw new Error(
          "Your security verification has expired. Please verify again."
        );
      }

      // Authenticate with Supabase.
      const { data, error } =
        await supabaseClient.auth.signInWithPassword({
          email,
          password,
          options: {
            captchaToken: captchaToken
          }
        });

      if (error) {
        throw error;
      }

      if (!data.session) {
        throw new Error("Login succeeded but no session was returned.");
      }

      await goToApp();

    } catch (err) {
      console.error("Login failed:", err);

      errorBox.textContent =
        err.message || "Sign in failed. Please try again.";

      errorBox.style.display = "block";

      // Clear and reset CAPTCHA.
      captchaToken = null;

      if (
        loginTurnstileWidgetId !== null &&
        window.turnstile
      ) {
        window.turnstile.reset(loginTurnstileWidgetId);
      }

    } finally {
      btn.disabled = false;
      btn.textContent = "Sign in";
    }
  });
