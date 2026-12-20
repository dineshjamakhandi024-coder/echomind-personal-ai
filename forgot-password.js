// =========================================================================
// EchoMind AI — Forgot Password Validation & Backend Integration
// =========================================================================

document.addEventListener("DOMContentLoaded", () => {
    const form = document.getElementById("forgotForm");
    if (!form || !window.EchoMindAuth) return;

    const auth = window.EchoMindAuth;
    const emailInput = document.getElementById("forgotEmail");
    const submitBtn = document.getElementById("forgotSubmitBtn");
    const alertBox = document.getElementById("authAlert");

    if (emailInput) {
        emailInput.addEventListener("input", () => {
            auth.clearFieldError(emailInput);
            auth.clearAlert(alertBox);
        });
    }

    form.addEventListener("submit", async (e) => {
        e.preventDefault();
        auth.clearAlert(alertBox);

        const email = (emailInput ? emailInput.value : "").trim();
        if (!auth.isValidEmail(email)) {
            auth.setFieldError(emailInput, "Please enter a valid email address.");
            return;
        }

        auth.setLoading(submitBtn, true, "Sending reset link...", "Send Reset Link");
        const result = await auth.submitAuthRequest("/api/auth/forgot-password", { email });
        auth.setLoading(submitBtn, false, "Sending reset link...", "Send Reset Link");

        if (!result.ok) {
            auth.showAlert(alertBox, result.message, "error");
            return;
        }

        const serverMsg = (result.data && result.data.message)
            || "If an account exists for that email, a password reset link has been sent.";
        auth.showAlert(alertBox, serverMsg, "info");
    });
});
