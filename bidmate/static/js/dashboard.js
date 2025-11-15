(function () {
  const form = document.getElementById('filter-form');
  const resetButton = document.getElementById('reset-filters');
  const noticeTbody = document.getElementById('notice-rows');
  const predValue = document.getElementById('pred-value');
  const predStd = document.getElementById('pred-std');
  const statCount = document.getElementById('stat-count');
  const statRange = document.getElementById('stat-range');
  const statParticipants = document.getElementById('stat-participants');
  const chartCanvas = document.getElementById('ratio-chart');
  let chart;

  if (!form) {
    return;
  }

  const collectChecked = (name) =>
    Array.from(form.querySelectorAll(`input[name="${name}"]:checked`)).map(
      (input) => input.value
    );

  const buildParams = () => {
    const data = new URLSearchParams();
    const multiFields = ['regions', 'orgs', 'categories'];
    multiFields.forEach((name) => {
      collectChecked(name).forEach((value) => data.append(name, value));
    });
    ['price_min', 'price_max', 'date_from', 'date_to'].forEach((name) => {
      const input = form.querySelector(`[name="${name}"]`);
      if (input && input.value) {
        data.set(name, input.value);
      }
    });
    return data;
  };

  const renderTable = (rows) => {
    noticeTbody.innerHTML = '';
    rows.forEach((row) => {
      const tr = document.createElement('tr');
      const plannedPrice = Number(row.planned_price);
      const bidRatio = Number(row.bid_ratio);
      tr.innerHTML = `
        <td>${row.notice_name || ''}</td>
        <td>${row.ordering_org || ''}</td>
        <td>${row.region || ''}</td>
        <td>${plannedPrice ? plannedPrice.toLocaleString() : '-'}</td>
        <td>${bidRatio ? bidRatio.toFixed(2) : '-'}</td>
        <td>${row.input_at || ''}</td>
      `;
      noticeTbody.appendChild(tr);
    });
  };

  const renderMetrics = (predict, stats) => {
    if (predict) {
      predValue.textContent = `${predict.mean.toFixed(2)}%`;
      predStd.textContent = `표준편차 ${predict.std.toFixed(2)} (표본 ${predict.count})`;
    } else {
      predValue.textContent = '-';
      predStd.textContent = '예측을 위한 데이터가 부족합니다';
    }

    if (stats && stats.count) {
      statCount.textContent = stats.count;
      const min = Number(stats.min_ratio);
      const max = Number(stats.max_ratio);
      statRange.textContent = `${isFinite(min) ? min.toFixed(2) : '-'} ~ ${
        isFinite(max) ? max.toFixed(2) : '-'
      }`;
      const participants = Number(stats.participants_avg);
      statParticipants.textContent = isFinite(participants)
        ? participants.toFixed(1)
        : '-';
    } else {
      statCount.textContent = '0';
      statRange.textContent = '-';
      statParticipants.textContent = '-';
    }
  };

  const renderChart = (rows) => {
    if (!chartCanvas) {
      return;
    }
    const labels = rows.map((row) => row.notice_name || row.notice_id);
    const ratios = rows.map((row) => Number(row.bid_ratio));
    const data = {
      labels,
      datasets: [
        {
          label: '낙찰사정율',
          data: ratios,
          backgroundColor: 'rgba(13, 71, 161, 0.5)',
        },
      ],
    };
    if (chart) {
      chart.data = data;
      chart.update();
    } else {
      chart = new Chart(chartCanvas, {
        type: 'bar',
        data,
        options: {
          scales: {
            y: {
              beginAtZero: false,
            },
          },
        },
      });
    }
  };

  const fetchData = async () => {
    const params = buildParams();
    const urlPredict = `/api/predict?${params.toString()}`;
    const urlNotices = `/api/notices?${params.toString()}&limit=50`;
    const [predictRes, noticesRes] = await Promise.all([
      fetch(urlPredict),
      fetch(urlNotices),
    ]);
    const predictData = await predictRes.json();
    const noticesData = await noticesRes.json();
    renderMetrics(predictData.prediction, predictData.stats);
    renderTable(noticesData.data || []);
    renderChart((noticesData.data || []).filter((row) => row.bid_ratio));
  };

  form.addEventListener('submit', (event) => {
    event.preventDefault();
    fetchData();
  });

  if (resetButton) {
    resetButton.addEventListener('click', () => {
      form.reset();
      fetchData();
    });
  }

  fetchData();
})();
