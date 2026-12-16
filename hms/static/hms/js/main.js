
document.addEventListener("DOMContentLoaded", function () {

    const menuToggle = document.getElementById("menuToggle");
    const themeToggle = document.getElementById("themeToggle");

    // ==============================
    // Sidebar Toggle
    // ==============================

    menuToggle?.addEventListener("click", function () {

        if (window.innerWidth <= 768) {

            document.body.classList.toggle("sidebar-open");

        } else {

            document.body.classList.toggle("sidebar-hidden");

        }

    });


    // ==============================
    // Dark Mode
    // ==============================

    function applyTheme(isDark) {

        document.body.classList.toggle("dark-mode", isDark);

        document.documentElement.setAttribute(
            "data-bs-theme",
            isDark ? "dark" : "light"
        );

        if (themeToggle) {

            themeToggle.innerHTML = isDark
                ? '<i class="bi bi-sun-fill"></i>'
                : '<i class="bi bi-moon-stars-fill"></i>';

        }

    }


    // Load Saved Theme

    const savedTheme = localStorage.getItem("theme");

    applyTheme(savedTheme === "dark");


    // Change Theme

    themeToggle?.addEventListener("click", function () {

        const isDark =
            !document.body.classList.contains("dark-mode");

        applyTheme(isDark);

        localStorage.setItem(
            "theme",
            isDark ? "dark" : "light"
        );

    });


    // ==============================
    // Auto Close Notifications
    // ==============================

    setTimeout(function () {

        document.querySelectorAll(".messages-container .alert")
            .forEach(function (alert) {

                if (window.bootstrap) {

                    bootstrap.Alert
                        .getOrCreateInstance(alert)
                        .close();

                }

            });

    }, 4000);


    // ==============================
    // Animated Dashboard Counters
    // ==============================

    document.querySelectorAll("[data-count]")
        .forEach(function (counter) {

            const target = Number(counter.dataset.count);

            if (!Number.isFinite(target)) return;

            let current = 0;

            const increment = Math.max(1, Math.ceil(target / 60));

            const timer = setInterval(function () {

                current = Math.min(current + increment, target);

                counter.textContent = current.toLocaleString();

                if (current >= target) {
                    clearInterval(timer);
                }

            }, 20);

        });

});
