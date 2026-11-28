/**
 * Chart.js initialization for Dashboard progression and Feedback Report breakdowns.
 */
(() => {
  const rootStyles = getComputedStyle(document.documentElement);
  const themeColor = (name, fallback) =>
    rootStyles.getPropertyValue(name).trim() || fallback;
  const primaryRgb = themeColor("--primary-rgb", "45, 212, 191");
  const chartColors = {
    text: themeColor("--text-muted", "#a4b1c6"),
    grid: themeColor("--border", "#2a3a52"),
    primary: themeColor("--primary", "#2dd4bf"),
    success: themeColor("--success", "#34d399"),
    warning: themeColor("--warning", "#fbbf24"),
  };
  const chartOptions = {
    plugins: {
      legend: { labels: { color: chartColors.text } },
      tooltip: {
        backgroundColor: "#0b1728",
        titleColor: "#eef5ff",
        bodyColor: "#cbd8e8",
        borderColor: chartColors.grid,
        borderWidth: 1,
      },
    },
    scales: {
      x: {
        ticks: { color: chartColors.text },
        grid: { color: chartColors.grid },
      },
      y: {
        ticks: { color: chartColors.text },
        grid: { color: chartColors.grid },
      },
    },
  };

  const dashCanvas = document.getElementById("dashboardProgressChart");
  const dashDataEl = document.getElementById("dashboard-chart-data");

  if (dashCanvas && dashDataEl) {
    if (typeof Chart === "undefined") {
      const fb = document.getElementById("dashboard-chart-fallback");
      if (fb) fb.hidden = false;
    } else {
      const chartData = JSON.parse(dashDataEl.textContent);
      if (chartData.labels && chartData.labels.length > 0) {
        new Chart(dashCanvas, {
          type: "line",
          data: {
            labels: chartData.labels,
            datasets: [
              {
                label: "Overall Score",
                data: chartData.overall,
                borderColor: chartColors.primary,
                backgroundColor: `rgba(${primaryRgb}, 0.12)`,
                tension: 0.25,
                fill: true,
                borderWidth: 3,
              },
              {
                label: "Verbal Score",
                data: chartData.verbal,
                borderColor: chartColors.success,
                backgroundColor: "transparent",
                tension: 0.25,
                borderWidth: 2,
              },
              {
                label: "Non-Verbal Score",
                data: chartData.nonverbal,
                borderColor: chartColors.warning,
                backgroundColor: "transparent",
                borderDash: [5, 5],
                tension: 0.25,
                borderWidth: 2,
              },
            ],
          },
          options: {
            responsive: true,
            maintainAspectRatio: false,
            scales: {
              y: {
                ...chartOptions.scales.y,
                min: 0,
                max: 100,
                title: { display: true, text: "Score (%)" },
              },
              x: chartOptions.scales.x,
            },
            plugins: chartOptions.plugins,
          },
        });
      }
    }
  }

  const reportCanvas = document.getElementById("reportBreakdownChart");
  const reportDataEl = document.getElementById("report-chart-data");

  if (reportCanvas && reportDataEl) {
    if (typeof Chart === "undefined") {
      const fb = document.getElementById("report-chart-fallback");
      if (fb) fb.hidden = false;
    } else {
      const data = JSON.parse(reportDataEl.textContent);
      const labels = ["Overall", "Verbal", "Grammar", "Relevance"];
      const values = [data.overall, data.verbal, data.grammar, data.relevance];
      const colors = [chartColors.primary, chartColors.success, "#38bdf8", "#a78bfa"];

      if (data.hasNonverbal) {
        labels.splice(2, 0, "Non-Verbal");
        values.splice(2, 0, data.nonverbal);
        colors.splice(2, 0, chartColors.warning);
      }

      new Chart(reportCanvas, {
        type: "bar",
        data: {
          labels,
          datasets: [
            {
              label: "Score (0-100)",
              data: values,
              backgroundColor: colors,
              borderRadius: 6,
            },
          ],
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          plugins: {
            legend: { display: false },
            tooltip: chartOptions.plugins.tooltip,
          },
          scales: {
            y: {
              ...chartOptions.scales.y,
              min: 0,
              max: 100,
            },
            x: chartOptions.scales.x,
          },
        },
      });
    }
  }
})();
