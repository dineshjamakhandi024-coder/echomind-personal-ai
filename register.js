// =========================================================================
// EchoMind AI — Registration Form Validation & Backend Integration
// =========================================================================

document.addEventListener("DOMContentLoaded", () => {
    const form = document.getElementById("registerForm");
    if (!form || !window.EchoMindAuth) return;

    const auth = window.EchoMindAuth;
    const nameInput = document.getElementById("regName");
    const emailInput = document.getElementById("regEmail");
    const passInput = document.getElementById("regPassword");
    const confirmInput = document.getElementById("regConfirmPassword");
    const submitBtn = document.getElementById("registerSubmitBtn");
    const alertBox = document.getElementById("authAlert");

    const ruleLen = document.getElementById("ruleLen");
    const ruleLetter = document.getElementById("ruleLetter");
    const ruleNumber = document.getElementById("ruleNumber");
    const ruleMatch = document.getElementById("ruleMatch");

    function updatePasswordRules() {
        const pwd = passInput ? passInput.value : "";
        const conf = confirmInput ? confirmInput.value : "";

        const hasLen = pwd.length >= 8;
        const hasLetter = /[A-Za-z]/.test(pwd);
        const hasNumber = /\d/.test(pwd);
        const matches = pwd.length > 0 && pwd === conf;

        if (ruleLen) ruleLen.classList.toggle("met", hasLen);
        if (ruleLetter) ruleLetter.classList.toggle("met", hasLetter);
        if (ruleNumber) ruleNumber.classList.toggle("met", hasNumber);
        if (ruleMatch) ruleMatch.classList.toggle("met", matches);

        return { hasLen, hasLetter, hasNumber, matches };
    }

    [nameInput, emailInput, passInput, confirmInput].forEach((el) => {
        if (!el) return;
        el.addEventListener("input", () => {
            auth.clearFieldError(el);
            auth.clearAlert(alertBox);
            if (el === passInput || el === confirmInput) {
                updatePasswordRules();
            }
        });
    });

    form.addEventListener("submit", async (e) => {
        e.preventDefault();
        auth.clearAlert(alertBox);

        const fullName = (nameInput ? nameInput.value : "").trim();
        const email = (emailInput ? emailInput.value : "").trim();
        const password = passInput ? passInput.value : "";
        const confirmPassword = confirmInput ? confirmInput.value : "";
        const rules = updatePasswordRules();
        let valid = true;

        if (fullName.length < 2) {
            auth.setFieldError(nameInput, "Please enter your full name (at least 2 characters).");
            valid = false;
        }
        if (!auth.isValidEmail(email)) {
            auth.setFieldError(emailInput, "Please enter a valid email address.");
            valid = false;
        }
        if (!rules.hasLen || !rules.hasLetter || !rules.hasNumber) {
            auth.setFieldError(passInput, "Password must be at least 8 characters with a letter and a number.");
            valid = false;
        }
        if (password !== confirmPassword) {
            auth.setFieldError(confirmInput, "Passwords do not match.");
            valid = false;
        }
        if (!valid) return;

        auth.setLoading(submitBtn, true, "Creating account...", "Create Account");
        const result = await auth.submitAuthRequest("/api/auth/register", {
            fullName,
            email,
            password
        });
        auth.setLoading(submitBtn, false, "Creating account...", "Create Account");

        if (!result.ok) {
            auth.showAlert(alertBox, result.message, "error");
            return;
        }

        const redirectTarget = (result.data && result.data.redirectUrl) || "login.html?registered=1";
        window.location.href = redirectTarget;
    });
});
