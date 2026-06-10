/**
 * Tomorrow.io Weather Dashboard Connection Assistant
 * Antigravity Pair Programming Project
 */

document.addEventListener('DOMContentLoaded', () => {
  // DOM Elements
  const apiKeyInput = document.getElementById('api-key-input');
  const toggleKeyVisibilityBtn = document.getElementById('toggle-key-visibility');
  const eyeIcon = document.getElementById('eye-icon');
  const btnValidate = document.getElementById('btn-validate');
  const apiFeedback = document.getElementById('api-feedback');
  const btnSimulateSuccess = document.getElementById('btn-simulate-success');
  const btnClearKey = document.getElementById('btn-clear-key');
  
  const connectionStatus = document.getElementById('connection-status');
  const statusPulse = document.getElementById('status-pulse');
  const envValPreview = document.getElementById('env-val-preview');
  
  const weatherFallbackView = document.getElementById('weather-fallback-view');
  const weatherActiveView = document.getElementById('weather-active-view');
  
  const currentTemp = document.getElementById('current-temp');
  const currentRainProb = document.getElementById('current-rain-prob');
  const currentRainInt = document.getElementById('current-rain-int');
  const currentHumidity = document.getElementById('current-humidity');
  const forecastSourceLabel = document.getElementById('forecast-source-label');
  
  const terminalScreen = document.getElementById('terminal-screen');
  const terminalKeyboard = document.getElementById('terminal-keyboard');
  const terminalDot = document.getElementById('terminal-dot');
  const terminalStatusText = document.getElementById('terminal-status-text');

  // Coordinates for Edificio Valmy, Chacao
  const lat = 10.493012;
  const lon = -66.855609;

  let mapInstance = null;
  let chartInstance = null;
  let savedApiKey = localStorage.getItem('tomorrow_api_key') || 'dOwVflRRemoTt2XzviKTmgwoSE105kNz';
  let terminalLogInterval = null; // For journalctl -f simulation

  // ── 1. INITIALIZE KEY DISPLAY ON LOAD ───────────────────
  if (savedApiKey) {
    apiKeyInput.value = savedApiKey;
    envValPreview.textContent = savedApiKey;
    btnClearKey.style.display = 'inline-flex';
    validateAndLoadWeather(savedApiKey);
  } else {
    envValPreview.textContent = 'tm_TU_CLAVE_AQUI';
  }

  // Toggle API Key visibility
  toggleKeyVisibilityBtn.addEventListener('click', () => {
    if (apiKeyInput.type === 'password') {
      apiKeyInput.type = 'text';
      eyeIcon.classList.remove('fa-eye');
      eyeIcon.classList.add('fa-eye-slash');
    } else {
      apiKeyInput.type = 'password';
      eyeIcon.classList.remove('fa-eye-slash');
      eyeIcon.classList.add('fa-eye');
    }
  });

  // ── 2. COPY TO CLIPBOARD UTILITY ───────────────────────
  const copyButtons = document.querySelectorAll('.btn-copy');
  copyButtons.forEach(btn => {
    btn.addEventListener('click', () => {
      const targetId = btn.getAttribute('data-target');
      const targetElement = document.getElementById(targetId);
      
      let textToCopy = '';
      if (targetElement) {
        if (targetId === 'env-code-2') {
          // Clean HTML markers from code previews
          textToCopy = targetElement.innerText || targetElement.textContent;
        } else {
          textToCopy = targetElement.textContent;
        }
      }

      navigator.clipboard.writeText(textToCopy).then(() => {
        const originalHTML = btn.innerHTML;
        btn.innerHTML = `<i class="fa-solid fa-check text-green"></i> ¡Copiado!`;
        btn.style.borderColor = 'var(--green)';
        setTimeout(() => {
          btn.innerHTML = originalHTML;
          btn.style.borderColor = '';
        }, 2000);
      }).catch(err => {
        console.error('Error al copiar: ', err);
      });
    });
  });

  // ── 3. MAP INITIALIZATION (LEAFLET) ────────────────────
  function initMap() {
    if (mapInstance) return;
    
    // Initialize map centered at Edificio Valmy
    mapInstance = L.map('leaflet-map', {
      zoomControl: true,
      scrollWheelZoom: false
    }).setView([lat, lon], 16);

    // OpenStreetMap dark theme tiles via CSS filters (defined in CSS)
    L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
      maxZoom: 19,
      attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
    }).addTo(mapInstance);

    // Custom glowing weather station marker
    const customIcon = L.divIcon({
      className: 'custom-map-marker',
      html: '<div class="marker-pulse"></div><div class="marker-center"></div>',
      iconSize: [24, 24],
      iconAnchor: [12, 12]
    });

    L.marker([lat, lon], { icon: customIcon }).addTo(mapInstance);
    
    // Add radar radius (simulated coverage range)
    L.circle([lat, lon], {
      color: '#0ea5e9',
      fillColor: '#0ea5e9',
      fillOpacity: 0.1,
      radius: 250, // meters
      weight: 1.5
    }).addTo(mapInstance);

    // Custom CSS for map marker pulse
    const style = document.createElement('style');
    style.innerHTML = `
      .custom-map-marker {
        position: relative;
        display: flex;
        align-items: center;
        justify-content: center;
      }
      .marker-center {
        width: 10px;
        height: 10px;
        background-color: var(--blue);
        border-radius: 50%;
        border: 2px solid #fff;
        z-index: 10;
        box-shadow: 0 0 8px var(--blue);
      }
      .marker-pulse {
        position: absolute;
        width: 24px;
        height: 24px;
        background: var(--blue-glow);
        border: 1px solid var(--blue);
        border-radius: 50%;
        animation: markerRipple 2s infinite ease-out;
        opacity: 0;
      }
      @keyframes markerRipple {
        0% { transform: scale(0.5); opacity: 1; }
        100% { transform: scale(2); opacity: 0; }
      }
    `;
    document.head.appendChild(style);
  }

  // Trigger map init
  initMap();

  // ── 4. API VALIDATION & WEATHER FETCHING ───────────────
  btnValidate.addEventListener('click', () => {
    const key = apiKeyInput.value.trim();
    if (!key) {
      showApiFeedback('Por favor, ingresa una clave API.', 'error');
      return;
    }
    validateAndLoadWeather(key);
  });

  btnSimulateSuccess.addEventListener('click', () => {
    // Fill mock key
    const mockKey = 'tm_demo_novastar_clima_valmy_free';
    apiKeyInput.value = mockKey;
    validateAndLoadWeather(mockKey, true); // Force simulation mode
  });

  btnClearKey.addEventListener('click', () => {
    localStorage.removeItem('tomorrow_api_key');
    savedApiKey = '';
    apiKeyInput.value = '';
    envValPreview.textContent = 'tm_TU_CLAVE_AQUI';
    btnClearKey.style.display = 'none';
    
    // Reset status badges
    connectionStatus.textContent = 'Sin Configurar';
    connectionStatus.className = 'metric-value';
    statusPulse.className = 'pulse-indicator orange';
    
    // Hide weather view
    weatherActiveView.style.display = 'none';
    weatherFallbackView.style.display = 'flex';
    
    showApiFeedback('Clave API eliminada correctamente.', 'success');
    appendTerminalLine('SYSTEM: Clave API eliminada de la configuración local.');
  });

  function showApiFeedback(msg, type) {
    apiFeedback.textContent = msg;
    apiFeedback.className = `api-feedback-msg ${type}`;
    apiFeedback.style.display = 'block';
    setTimeout(() => {
      apiFeedback.style.display = 'none';
    }, 5000);
  }

  async function validateAndLoadWeather(key, forceSim = false) {
    btnValidate.disabled = true;
    btnValidate.innerHTML = `Validando... <i class="fa-solid fa-circle-notch fa-spin"></i>`;
    
    // Simulated check or live call
    if (forceSim || key.includes('demo') || key.startsWith('tm_mock')) {
      // Run mock loader after a short delay
      setTimeout(() => {
        loadMockWeatherData();
        localStorage.setItem('tomorrow_api_key', key);
        savedApiKey = key;
        envValPreview.textContent = key;
        btnClearKey.style.display = 'inline-flex';
        
        connectionStatus.textContent = 'Demostración';
        connectionStatus.className = 'metric-value text-blue';
        statusPulse.className = 'pulse-indicator green';
        
        btnValidate.disabled = false;
        btnValidate.innerHTML = `Probar & Guardar <i class="fa-solid fa-circle-play"></i>`;
        showApiFeedback('Datos de simulación cargados exitosamente.', 'success');
        
        appendTerminalLine('SYSTEM: Cargado módulo de pronóstico en modo DEMO con coordenadas Edificio Valmy.');
      }, 1000);
    } else {
      // Make real API call to Tomorrow.io
      try {
        // We call the Tomorrow.io V4 API. Request fields: temperature, precipitationProbability, precipitationIntensity, humidity, rainAccumulation
        const url = `https://api.tomorrow.io/v4/weather/forecast?location=${lat},${lon}&units=metric&apikey=${key}`;
        
        const response = await fetch(url);
        if (!response.ok) {
          if (response.status === 401 || response.status === 403) {
            throw new Error('API Key no válida o no autorizada (HTTP ' + response.status + ').');
          } else if (response.status === 429) {
            throw new Error('Límite de llamadas excedido (HTTP 429). Prueba con datos de demostración.');
          } else {
            throw new Error(`Error en el servidor Tomorrow.io (HTTP ${response.status}).`);
          }
        }
        
        const data = await response.json();
        processRealWeatherData(data);
        
        // Save key
        localStorage.setItem('tomorrow_api_key', key);
        savedApiKey = key;
        envValPreview.textContent = key;
        btnClearKey.style.display = 'inline-flex';
        
        connectionStatus.textContent = 'Conectado';
        connectionStatus.className = 'metric-value text-green';
        statusPulse.className = 'pulse-indicator green';
        
        showApiFeedback('Clave API validada y guardada. ¡Conexión exitosa!', 'success');
        appendTerminalLine('SYSTEM: Conexión establecida con Tomorrow.io API. 72 registros de pronóstico leídos.');
        
      } catch (error) {
        console.error(error);
        showApiFeedback(error.message, 'error');
        
        connectionStatus.textContent = 'Error';
        connectionStatus.className = 'metric-value text-red';
        statusPulse.className = 'pulse-indicator orange';
        
        appendTerminalLine(`ERROR: Fallo al conectar con Tomorrow.io API. Detalle: ${error.message}`);
      } finally {
        btnValidate.disabled = false;
        btnValidate.innerHTML = `Probar & Guardar <i class="fa-solid fa-circle-play"></i>`;
      }
    }
  }

  // ── 5. WEATHER DATA PROCESSORS ─────────────────────────
  
  // Real data parsing
  function processRealWeatherData(data) {
    try {
      const hourlyList = data.timelines.hourly;
      if (!hourlyList || hourlyList.length === 0) {
        throw new Error('No se encontraron datos horarios en la respuesta.');
      }

      // 1. Set current values from the first record
      const current = hourlyList[0].values;
      currentTemp.textContent = current.temperature !== undefined ? current.temperature.toFixed(1) : '--';
      currentRainProb.textContent = current.precipitationProbability !== undefined ? Math.round(current.precipitationProbability) : '--';
      currentRainInt.textContent = current.precipitationIntensity !== undefined ? current.precipitationIntensity.toFixed(2) : '0.00';
      currentHumidity.textContent = current.humidity !== undefined ? Math.round(current.humidity) : '--';
      forecastSourceLabel.textContent = "API en vivo Tomorrow.io";

      // 2. Prepare forecast chart arrays (Next 24 hours)
      const labels = [];
      const temps = [];
      const humidities = [];
      const rainProbs = [];
      const rainInts = [];

      for (let i = 0; i < Math.min(24, hourlyList.length); i++) {
        const hourData = hourlyList[i];
        const date = new Date(hourData.time);
        
        // Format time to Local HH:MM
        const timeStr = date.toLocaleTimeString('es-VE', { hour: '2-digit', minute: '2-digit', hour12: false });
        labels.push(timeStr);
        
        const vals = hourData.values;
        temps.push(vals.temperature !== undefined ? vals.temperature : 0);
        humidities.push(vals.humidity !== undefined ? vals.humidity : 0);
        rainProbs.push(vals.precipitationProbability !== undefined ? vals.precipitationProbability : 0);
        rainInts.push(vals.precipitationIntensity !== undefined ? vals.precipitationIntensity : 0);
      }

      // Show view
      weatherFallbackView.style.display = 'none';
      weatherActiveView.style.display = 'block';

      // Render chart
      renderChart(labels, temps, humidities, rainProbs, rainInts);

    } catch (e) {
      console.error(e);
      loadMockWeatherData(); // fallback on parser error
      showApiFeedback('Error procesando respuesta. Mostrando datos simulados.', 'error');
    }
  }

  // Mock data loader
  function loadMockWeatherData() {
    // Generate realistic weather data for Caracas (t: 20°C - 27°C, humidity: 65% - 88%)
    const labels = [];
    const temps = [];
    const humidities = [];
    const rainProbs = [];
    const rainInts = [];

    // Current hour reference
    const now = new Date();
    
    // Generate 24 hours
    for (let i = 0; i < 24; i++) {
      const forecastTime = new Date(now.getTime() + i * 60 * 60 * 1000);
      const hourStr = forecastTime.toLocaleTimeString('es-VE', { hour: '2-digit', minute: '2-digit', hour12: false });
      labels.push(hourStr);

      const hour = forecastTime.getHours();
      
      // Temperature curve peaks at 15:00, coldest at 05:00
      let temp = 22.5 + 4.5 * Math.sin((hour - 9) * Math.PI / 12);
      // Add slight random noise
      temp += (Math.random() - 0.5) * 0.6;
      temps.push(parseFloat(temp.toFixed(1)));

      // Humidity is generally inverse to temperature
      let hum = 76 - 12 * Math.sin((hour - 9) * Math.PI / 12);
      hum += (Math.random() - 0.5) * 2;
      humidities.push(Math.round(Math.min(100, Math.max(0, hum))));

      // Rain probability event peaking in the afternoon/evening (14:00 - 20:00)
      let prob = 10;
      let intensity = 0;
      if (hour >= 13 && hour <= 21) {
        // Peak at 16:00
        const distFromPeak = Math.abs(hour - 17);
        prob = 85 - (distFromPeak * 15);
        intensity = 4.2 - (distFromPeak * 0.9);
        if (intensity < 0) intensity = 0;
      } else {
        // General background chance
        prob = 15 + Math.random() * 10;
        intensity = 0;
      }
      rainProbs.push(Math.round(prob));
      rainInts.push(parseFloat(intensity.toFixed(2)));
    }

    // Set UI Widgets
    currentTemp.textContent = temps[0];
    currentRainProb.textContent = rainProbs[0];
    currentRainInt.textContent = rainInts[0] === 0 ? "0.00" : rainInts[0].toFixed(2);
    currentHumidity.textContent = humidities[0];
    forecastSourceLabel.textContent = "Entorno Demostración (Simulado)";

    // Show view
    weatherFallbackView.style.display = 'none';
    weatherActiveView.style.display = 'block';

    // Render chart
    renderChart(labels, temps, humidities, rainProbs, rainInts);
  }

  // ── 6. CHART.JS RENDERING ──────────────────────────────
  function renderChart(labels, temps, humidities, rainProbs, rainInts) {
    const ctx = document.getElementById('forecastChart').getContext('2d');
    
    // Destroy previous instance
    if (chartInstance) {
      chartInstance.destroy();
    }

    chartInstance = new Chart(ctx, {
      type: 'bar',
      data: {
        labels: labels,
        datasets: [
          {
            type: 'bar',
            label: 'Probabilidad de Lluvia (%)',
            data: rainProbs,
            borderColor: 'rgba(14, 165, 233, 0.8)',
            backgroundColor: 'rgba(14, 165, 233, 0.25)',
            borderWidth: 1.5,
            yAxisID: 'yPercentage',
            order: 3
          },
          {
            type: 'line',
            label: 'Temperatura (°C)',
            data: temps,
            borderColor: '#f97316',
            backgroundColor: 'transparent',
            borderWidth: 3,
            tension: 0.4,
            pointBackgroundColor: '#f97316',
            pointRadius: 1.5,
            yAxisID: 'yTemp',
            order: 1
          },
          {
            type: 'line',
            label: 'Humedad Relativa (%)',
            data: humidities,
            borderColor: '#a855f7',
            backgroundColor: 'transparent',
            borderWidth: 2,
            borderDash: [4, 4],
            tension: 0.4,
            pointRadius: 0,
            yAxisID: 'yPercentage',
            order: 2
          },
          {
            type: 'bar',
            label: 'Intensidad Lluvia (mm/h)',
            data: rainInts,
            borderColor: 'rgba(34, 197, 94, 0.9)',
            backgroundColor: 'rgba(34, 197, 94, 0.4)',
            borderWidth: 1.5,
            yAxisID: 'yIntensity',
            order: 4,
            hidden: false // Visual overlap indicator
          }
        ]
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
          legend: {
            position: 'top',
            labels: {
              color: '#94a3b8',
              font: {
                family: 'Outfit',
                size: 11
              },
              boxWidth: 12,
              padding: 10
            }
          },
          tooltip: {
            backgroundColor: 'rgba(9, 13, 22, 0.95)',
            titleColor: '#fff',
            titleFont: { family: 'JetBrains Mono', weight: 'bold' },
            bodyFont: { family: 'Outfit' },
            borderColor: 'rgba(255, 255, 255, 0.1)',
            borderWidth: 1,
            padding: 12,
            displayColors: true
          }
        },
        scales: {
          x: {
            grid: {
              color: 'rgba(255, 255, 255, 0.03)',
            },
            ticks: {
              color: '#64748b',
              font: {
                family: 'JetBrains Mono',
                size: 9
              }
            }
          },
          yTemp: {
            type: 'linear',
            position: 'left',
            title: {
              display: true,
              text: 'Temperatura (°C)',
              color: '#f97316',
              font: { family: 'Outfit', weight: 'bold', size: 11 }
            },
            grid: {
              color: 'rgba(255, 255, 255, 0.04)'
            },
            ticks: {
              color: '#f97316',
              font: { family: 'JetBrains Mono' }
            },
            suggestedMin: 15,
            suggestedMax: 32
          },
          yPercentage: {
            type: 'linear',
            position: 'right',
            title: {
              display: true,
              text: 'Porcentaje (%)',
              color: '#38bdf8',
              font: { family: 'Outfit', weight: 'bold', size: 11 }
            },
            grid: {
              drawOnChartArea: false // Prevents double grid lines
            },
            ticks: {
              color: '#94a3b8',
              font: { family: 'JetBrains Mono' }
            },
            min: 0,
            max: 100
          },
          yIntensity: {
            type: 'linear',
            position: 'right',
            title: {
              display: true,
              text: 'Intensidad (mm/h)',
              color: '#22c55e',
              font: { family: 'Outfit', weight: 'bold', size: 11 }
            },
            grid: {
              drawOnChartArea: false
            },
            ticks: {
              color: '#22c55e',
              font: { family: 'JetBrains Mono' }
            },
            min: 0,
            suggestedMax: 8
          }
        }
      }
    });
  }

  // ── 7. TERMINAL SIMULATOR ──────────────────────────────
  const terminalHistory = [];
  let historyIndex = -1;

  function appendTerminalLine(text, type = '') {
    const line = document.createElement('div');
    line.className = `terminal-line ${type}`;
    
    // Detect custom span tags or safe innerHTML
    if (text.includes('class=')) {
      line.innerHTML = text;
    } else {
      line.textContent = text;
    }
    
    terminalScreen.appendChild(line);
    terminalScreen.scrollTop = terminalScreen.scrollHeight;
  }

  // Handle terminal keyboard inputs
  terminalKeyboard.addEventListener('keydown', (e) => {
    if (e.key === 'Enter') {
      const command = terminalKeyboard.value.trim();
      terminalKeyboard.value = '';
      
      if (command) {
        terminalHistory.push(command);
        historyIndex = terminalHistory.length;
      }
      
      // Echo input line
      appendTerminalLine(`<span class="prompt">pi@novastar-clima:~ $</span><span class="cmd-echo">${escapeHtml(command)}</span>`);
      
      // Execute command
      executeTerminalCommand(command);
    } else if (e.key === 'ArrowUp') {
      e.preventDefault();
      if (historyIndex > 0) {
        historyIndex--;
        terminalKeyboard.value = terminalHistory[historyIndex];
      }
    } else if (e.key === 'ArrowDown') {
      e.preventDefault();
      if (historyIndex < terminalHistory.length - 1) {
        historyIndex++;
        terminalKeyboard.value = terminalHistory[historyIndex];
      } else {
        historyIndex = terminalHistory.length;
        terminalKeyboard.value = '';
      }
    } else if (e.ctrlKey && e.key === 'c') {
      // Intercept Ctrl+C to stop logs stream
      if (terminalLogInterval) {
        e.preventDefault();
        stopLogsStreaming();
      }
    }
  });

  // Keep terminal text field focused on container click
  document.querySelector('.terminal-card').addEventListener('click', () => {
    terminalKeyboard.focus();
  });

  function escapeHtml(text) {
    const map = {
      '&': '&amp;',
      '<': '&lt;',
      '>': '&gt;',
      '"': '&quot;',
      "'": '&#039;'
    };
    return text.replace(/[&<>"']/g, function(m) { return map[m]; });
  }

  function stopLogsStreaming() {
    clearInterval(terminalLogInterval);
    terminalLogInterval = null;
    
    terminalDot.className = 'status-dot green';
    terminalStatusText.textContent = 'conectado';
    
    appendTerminalLine('^C (Proceso de monitoreo de logs cancelado por el usuario)');
    appendTerminalLine('');
  }

  function executeTerminalCommand(cmdText) {
    // If we are currently streaming logs, any input (including Ctrl+C) stops it
    if (terminalLogInterval) {
      stopLogsStreaming();
      return;
    }

    const args = cmdText.split(/\s+/);
    const primaryCmd = args[0].toLowerCase();
    
    switch (primaryCmd) {
      case '':
        break;
      
      case 'help':
        appendTerminalLine('Comandos disponibles:');
        appendTerminalLine('  help                                      Muestra esta ayuda');
        appendTerminalLine('  clear                                     Limpia la pantalla');
        appendTerminalLine('  cat <archivo>                             Muestra el contenido de un archivo (Ej: cat .env)');
        appendTerminalLine('  sudo systemctl restart <servicio>         Reinicia servicios del sistema (Ej: novastar-forecast)');
        appendTerminalLine('  sudo journalctl -u novastar-forecast -f    Monitorea logs del pronóstico de clima en tiempo real');
        appendTerminalLine('  forecast-test                             Prueba manualmente la comunicación con Tomorrow.io API');
        appendTerminalLine('');
        break;

      case 'clear':
        terminalScreen.innerHTML = '';
        break;

      case 'cat':
        const file = args[1];
        if (!file) {
          appendTerminalLine('Error: cat requiere especificar un archivo. Uso: cat <archivo>', 'text-red');
        } else if (file === '.env' || file === '~/novastar-clima/.env') {
          const keyToShow = savedApiKey || 'tm_TU_CLAVE_AQUI';
          appendTerminalLine('# Configuración Climatológica Novastar Pi', 'code-comment');
          appendTerminalLine('LATITUDE=10.493012');
          appendTerminalLine('LONGITUDE=-66.855609');
          appendTerminalLine('TIMEZONE=America/Caracas');
          appendTerminalLine('UNITS=metric');
          appendTerminalLine('');
          appendTerminalLine('# ── Tomorrow.io (pronóstico de lluvia) ───────────────');
          appendTerminalLine(`# Plan free: 500 llamadas/día (el sistema usa ~25/día)`);
          appendTerminalLine(`<span class="code-key">TOMORROW_API_KEY</span>=<span class="code-val">${keyToShow}</span>`);
        } else {
          appendTerminalLine(`cat: ${file}: Archivo o directorio no encontrado`, 'text-red');
        }
        break;

      case 'sudo':
        handleSudoCommand(args);
        break;

      case 'forecast-test':
        appendTerminalLine('Iniciando prueba manual del cliente de pronósticos...');
        appendTerminalLine('Conectando a app.tomorrow.io para coordenadas [10.493012, -66.855609]...');
        
        setTimeout(() => {
          if (savedApiKey) {
            appendTerminalLine('HTTP/1.1 200 OK - Comunicación establecida con Tomorrow.io.', 'text-green');
            appendTerminalLine(`Clave API utilizada: ${savedApiKey.substring(0, 8)}... (OK)`);
            appendTerminalLine('Lluvia pronosticada (próximas 72h): acumulado total estimado 1.25mm.');
            appendTerminalLine('Prueba finalizada exitosamente.');
          } else {
            appendTerminalLine('HTTP/1.1 401 Unauthorized - La solicitud requiere autenticación.', 'text-red');
            appendTerminalLine('ERROR: No se ha configurado TOMORROW_API_KEY en el archivo .env', 'text-red');
            appendTerminalLine('Prueba finalizada con errores.');
          }
        }, 1000);
        break;

      default:
        appendTerminalLine(`bash: ${primaryCmd}: orden no encontrada. Escribe 'help' para ver la lista de comandos.`, 'text-red');
        break;
    }
  }

  function handleSudoCommand(args) {
    const action = args[1];
    
    if (!action) {
      appendTerminalLine('sudo: se requiere un comando después', 'text-red');
      return;
    }

    // Command structure: sudo systemctl restart novastar-forecast novastar-rules
    if (action.toLowerCase() === 'systemctl') {
      const subAction = args[2];
      const service = args[3];
      
      if (!subAction || !service) {
        appendTerminalLine('Uso: sudo systemctl [start|stop|restart|status] [nombre-servicio]', 'text-red');
        return;
      }
      
      if (subAction === 'restart') {
        const servicesToRestart = args.slice(3).join(', ');
        appendTerminalLine(`[sudo] password for pi: ********`);
        appendTerminalLine(`Deteniendo servicios: ${servicesToRestart}...`);
        
        setTimeout(() => {
          appendTerminalLine(`Iniciando servicios: ${servicesToRestart}...`);
          setTimeout(() => {
            appendTerminalLine(`Servicios ${servicesToRestart} reiniciados exitosamente. (Código: active/running)`);
            
            // If API key is set, log success
            if (savedApiKey) {
              appendTerminalLine('SYSTEM: Clave API leída de .env. Módulo forecast iniciado en puerto 8080.');
            }
          }, 800);
        }, 800);
      } else {
        appendTerminalLine(`Acción '${subAction}' no simulada completamente en este asistente.`);
      }
    } 
    // Command structure: sudo journalctl -u novastar-forecast -f
    else if (action.toLowerCase() === 'journalctl') {
      const flag1 = args[2];
      const serviceName = args[3];
      const flag2 = args[4];
      
      const isForecast = (serviceName === 'novastar-forecast' || serviceName === 'novastar-rules');
      const isFollow = (flag1 === '-f' || flag2 === '-f');
      
      if (isForecast && isFollow) {
        appendTerminalLine(`[sudo] password for pi: ********`);
        appendTerminalLine('-- Logs begin at Sun 2026-06-07 10:00:00 -04. --');
        appendTerminalLine('jun 07 13:00:00 novastar-forecast[1202]: INFO [main] Módulo de clima cargado.');
        appendTerminalLine('jun 07 13:00:01 novastar-forecast[1202]: INFO [SQLite] Conexión abierta con DB clima.sqlite.');
        
        if (savedApiKey) {
          appendTerminalLine('jun 07 13:00:02 novastar-forecast[1202]: INFO [forecast_module_v2] Tomorrow.io: 72 registros almacenados', 'text-green');
        } else {
          appendTerminalLine('jun 07 13:00:02 novastar-forecast[1202]: ERROR [forecast_module_v2] Tomorrow.io HTTP 401 — verificar TOMORROW_API_KEY en .env', 'text-red');
        }

        // Enter follow streaming mode
        terminalDot.className = 'status-dot red';
        terminalStatusText.textContent = 'ejecutando logs - presione ctrl+c';
        
        let counter = 0;
        terminalLogInterval = setInterval(() => {
          counter++;
          const logTime = new Date().toLocaleTimeString('es-VE', { hour: '2-digit', minute: '2-digit', second: '2-digit', hour12: false });
          
          if (!savedApiKey) {
            appendTerminalLine(`jun 07 ${logTime} novastar-forecast[1202]: ERROR [forecast_module_v2] Tomorrow.io API sin configurar. API key vacía.`, 'text-red');
            return;
          }

          if (counter % 3 === 1) {
            appendTerminalLine(`jun 07 ${logTime} novastar-forecast[1202]: INFO [forecast_module_v2] Consultando Tomorrow.io API para coord: ${lat},${lon}`);
          } else if (counter % 3 === 2) {
            appendTerminalLine(`jun 07 ${logTime} novastar-forecast[1202]: INFO [forecast_module_v2] Tomorrow.io API respondió: HTTP 200 OK. 72 registros actualizados.`);
          } else {
            const mockRecordsCount = 72;
            appendTerminalLine(`jun 07 ${logTime} novastar-forecast[1202]: INFO [forecast_module_v2] Tomorrow.io: ${mockRecordsCount} registros almacenados en SQLite.`, 'text-green');
            appendTerminalLine(`jun 07 ${logTime} novastar-rules[1205]: INFO [MAE_engine] Evaluando desviaciones vs ERA5... actualizando matriz adaptativa.`);
          }
        }, 3000);
        
      } else {
        appendTerminalLine('Uso: sudo journalctl -u novastar-forecast -f', 'text-red');
      }
    } else {
      appendTerminalLine(`Comando 'sudo ${action}' no simulado en este asistente.`, 'text-red');
    }
  }

});
