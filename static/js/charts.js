/**
 * Chart.js initialization for Dashboard progression and Feedback Report breakdowns.
 */
(() => {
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
                borderColor: "#1d4ed8",
                backgroundColor: "rgba(29, 78, 216, 0.12)",
                tension: 0.25,
                fill: true,
                borderWidth: 3,
              },
              {
                label: "Verbal Score",
                data: chartData.verbal,
                borderColor: "#15803d",
                backgroundColor: "transparent",
                tension: 0.25,
                borderWidth: 2,
              },
              {
                label: "Non-Verbal Score",
                data: chartData.nonverbal,
                borderColor: "#b45309",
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
                min: 0,
                max: 100,
                title: { display: true, text: "Score (%)" },
              },
            },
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
      const colors = ["#1d4ed8", "#15803d", "#0284c7", "#7c3aed"];

      if (data.hasNonverbal) {
        labels.splice(2, 0, "Non-Verbal");
        values.splice(2, 0, data.nonverbal);
        colors.splice(2, 0, "#b45309");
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
          },
          scales: {
            y: {
              min: 0,
              max: 100,
            },
          },
        },
      });
    }
  }
})();
