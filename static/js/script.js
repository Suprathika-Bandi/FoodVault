/**
 * FoodVault – A Smart Shelf Life Management System
 * Frontend UI Scripts, Preloader & Chart.js Visualizations
 */

document.addEventListener("DOMContentLoaded", function () {
  // 1. Preloader cycling text & dismissal
  initPreloader();

  // 2. Mobile Sidebar Toggle
  const sidebarToggleBtn = document.getElementById("sidebarToggleBtn");
  const sidebar = document.getElementById("appSidebar");
  if (sidebarToggleBtn && sidebar) {
    sidebarToggleBtn.addEventListener("click", function () {
      sidebar.classList.toggle("show");
    });
  }

  // 3. Initialize Charts if canvas elements exist
  initDashboardCharts();
  initAnalyticsCharts();

  // 4. Date validation listeners for Add Product / Batch form
  setupDateValidation();
});

/**
 * Handles FoodVault Preloader animation and automatic dismissal
 */
function initPreloader() {
  const preloader = document.getElementById("foodvault-preloader");
  if (!preloader) return;

  const messages = [
    "Keeping your inventory fresh...",
    "Preparing your FoodVault...",
    "Tracking freshness, reducing waste..."
  ];
  let msgIndex = 0;
  const textElem = document.getElementById("fvPreloaderText");

  const interval = setInterval(() => {
    if (textElem) {
      msgIndex = (msgIndex + 1) % messages.length;
      textElem.textContent = messages[msgIndex];
    }
  }, 1600);

  // Fade out preloader on window load
  window.addEventListener("load", function () {
    clearInterval(interval);
    preloader.style.opacity = "0";
    setTimeout(() => {
      preloader.style.display = "none";
    }, 350);
  });

  // Safety fallback: auto-hide after 2.5s if load event was already fired
  setTimeout(() => {
    if (preloader.style.display !== "none") {
      clearInterval(interval);
      preloader.style.opacity = "0";
      setTimeout(() => {
        preloader.style.display = "none";
      }, 350);
    }
  }, 2500);
}

/**
 * Initializes charts on the main Dashboard
 */
function initDashboardCharts() {
  const categoryCanvas = document.getElementById("categoryChart");
  const freshnessCanvas = document.getElementById("freshnessChart");
  const monthlyCanvas = document.getElementById("monthlyExpiryChart");

  if (!categoryCanvas && !freshnessCanvas && !monthlyCanvas) {
    return;
  }

  fetch("/api/charts")
    .then((response) => response.json())
    .then((data) => {
      // 1. Product Category Doughnut Chart
      if (categoryCanvas && data.categories) {
        new Chart(categoryCanvas, {
          type: "doughnut",
          data: {
            labels: data.categories.labels,
            datasets: [
              {
                data: data.categories.quantities,
                backgroundColor: [
                  "#104638",
                  "#20A464",
                  "#A3D94C",
                  "#0284C7",
                  "#6366F1",
                  "#F59E0B",
                  "#EC4899",
                  "#64748B"
                ],
                borderWidth: 2,
                borderColor: "#FFFFFF"
              }
            ]
          },
          options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
              legend: {
                position: "bottom",
                labels: {
                  boxWidth: 11,
                  font: { size: 11, family: "-apple-system, BlinkMacSystemFont, Segoe UI, sans-serif" },
                  padding: 8
                }
              },
              tooltip: {
                callbacks: {
                  label: function (context) {
                    const label = context.label || "";
                    const val = context.raw || 0;
                    return ` ${label}: ${val} units`;
                  }
                }
              }
            },
            cutout: "68%"
          }
        });
      }

      // 2. Freshness Status Distribution Chart
      if (freshnessCanvas && data.freshness) {
        new Chart(freshnessCanvas, {
          type: "bar",
          data: {
            labels: data.freshness.labels,
            datasets: [
              {
                label: "Batch Count",
                data: data.freshness.counts,
                backgroundColor: ["#20A464", "#F59E0B", "#EA580C", "#DC2626"],
                borderRadius: 5,
                maxBarThickness: 32
              }
            ]
          },
          options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
              legend: { display: false },
              tooltip: {
                callbacks: {
                  label: function (ctx) {
                    return ` ${ctx.raw} batches in this status`;
                  }
                }
              }
            },
            scales: {
              y: {
                beginAtZero: true,
                ticks: { precision: 0, font: { size: 10 } },
                grid: { color: "#EEF3F0" }
              },
              x: {
                grid: { display: false },
                ticks: { font: { size: 10.5, weight: "bold" } }
              }
            }
          }
        });
      }

      // 3. Monthly Expiry Trends Chart
      if (monthlyCanvas && data.monthly_trends) {
        new Chart(monthlyCanvas, {
          type: "line",
          data: {
            labels: data.monthly_trends.labels,
            datasets: [
              {
                label: "Units Expiring",
                data: data.monthly_trends.values,
                borderColor: "#20A464",
                backgroundColor: "rgba(32, 164, 100, 0.10)",
                fill: true,
                tension: 0.35,
                pointBackgroundColor: "#104638",
                pointBorderColor: "#FFFFFF",
                pointBorderWidth: 2,
                pointRadius: 4
              }
            ]
          },
          options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
              legend: { display: false }
            },
            scales: {
              y: {
                beginAtZero: true,
                ticks: { precision: 0, font: { size: 10 } },
                grid: { color: "#EEF3F0" }
              },
              x: {
                grid: { display: false },
                ticks: { font: { size: 10 } }
              }
            }
          }
        });
      }
    })
    .catch((err) => {
      console.warn("Could not load chart analytics API:", err);
    });
}

/**
 * Initializes dedicated Waste Analytics charts
 */
function initAnalyticsCharts() {
  const wasteCategoryCanvas = document.getElementById("wasteCategoryChart");
  if (!wasteCategoryCanvas) return;

  fetch("/api/charts")
    .then((res) => res.json())
    .then((data) => {
      if (wasteCategoryCanvas && data.freshness) {
        new Chart(wasteCategoryCanvas, {
          type: "pie",
          data: {
            labels: ["Safe Inventory", "At-Risk Inventory (0-3d)", "Expired Stock"],
            datasets: [
              {
                data: [
                  data.freshness.quantities[0],
                  data.freshness.quantities[1] + data.freshness.quantities[2],
                  data.freshness.quantities[3]
                ],
                backgroundColor: ["#20A464", "#F59E0B", "#DC2626"],
                borderColor: "#FFFFFF",
                borderWidth: 2
              }
            ]
          },
          options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
              legend: {
                position: "bottom",
                labels: { boxWidth: 10, font: { size: 11 } }
              }
            }
          }
        });
      }
    })
    .catch((e) => console.warn("Analytics chart load error:", e));
}

/**
 * Validates dates in forms before submission
 */
function setupDateValidation() {
  const pkgInput = document.getElementById("packaging_date");
  const expInput = document.getElementById("expiry_date");
  const mfgInput = document.getElementById("manufacturing_date");

  if (!pkgInput || !expInput) return;

  function validateDates() {
    const pkgDate = pkgInput.value ? new Date(pkgInput.value) : null;
    const expDate = expInput.value ? new Date(expInput.value) : null;
    const mfgDate = mfgInput && mfgInput.value ? new Date(mfgInput.value) : null;

    if (pkgDate && expDate && pkgDate > expDate) {
      expInput.setCustomValidity("Expiry date cannot be earlier than packaging date.");
    } else {
      expInput.setCustomValidity("");
    }

    if (mfgDate && pkgDate && mfgDate > pkgDate) {
      mfgInput.setCustomValidity("Manufacturing date cannot be after packaging date.");
    } else if (mfgInput) {
      mfgInput.setCustomValidity("");
    }
  }

  pkgInput.addEventListener("change", validateDates);
  expInput.addEventListener("change", validateDates);
  if (mfgInput) {
    mfgInput.addEventListener("change", validateDates);
  }
}
