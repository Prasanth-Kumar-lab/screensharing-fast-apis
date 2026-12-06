import json

def get_admin_html() -> str:
    return """<!DOCTYPE html>
<html lang="en" class="dark">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>ScreenShare AI • Super Admin Command Center</title>
  
  <!-- Fonts & Icons -->
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link href="https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@300;400;500;600;700;800&family=JetBrains+Mono:wght@400;600&display=swap" rel="stylesheet">
  <script src="https://cdn.tailwindcss.com"></script>
  <script src="https://unpkg.com/lucide@latest"></script>
  <script src="https://cdn.jsdelivr.net/npm/chart.js"></script>

  <script>
    tailwind.config = {
      darkMode: 'class',
      theme: {
        extend: {
          fontFamily: {
            sans: ['"Plus Jakarta Sans"', 'sans-serif'],
            mono: ['"JetBrains Mono"', 'monospace'],
          },
          colors: {
            brand: {
              cyan: '#00F0FF',
              emerald: '#10B981',
              amber: '#F59E0B',
              rose: '#EF4444',
              purple: '#8B5CF6',
              dark: '#080C14',
              surface: '#0F172A',
              card: '#131D33',
              border: 'rgba(255, 255, 255, 0.08)'
            }
          }
        }
      }
    }
  </script>

  <style>
    body {
      background-color: #080C14;
      background-image: 
        radial-gradient(at 0% 0%, rgba(0, 240, 255, 0.08) 0px, transparent 50%),
        radial-gradient(at 100% 0%, rgba(139, 92, 246, 0.08) 0px, transparent 50%),
        radial-gradient(at 50% 100%, rgba(16, 185, 129, 0.05) 0px, transparent 50%);
      background-attachment: fixed;
    }
    .glass-card {
      background: rgba(19, 29, 51, 0.65);
      backdrop-filter: blur(16px);
      -webkit-backdrop-filter: blur(16px);
      border: 1px solid rgba(255, 255, 255, 0.08);
      box-shadow: 0 10px 30px -10px rgba(0, 0, 0, 0.5);
    }
    .glass-card:hover {
      border-color: rgba(0, 240, 255, 0.25);
    }
    .glow-cyan {
      box-shadow: 0 0 20px -3px rgba(0, 240, 255, 0.35);
    }
    .glow-emerald {
      box-shadow: 0 0 20px -3px rgba(16, 185, 129, 0.35);
    }
    .glow-purple {
      box-shadow: 0 0 20px -3px rgba(139, 92, 246, 0.35);
    }
    .pulse-radar {
      animation: pulseRadar 2s cubic-bezier(0.4, 0, 0.6, 1) infinite;
    }
    @keyframes pulseRadar {
      0%, 100% { opacity: 1; transform: scale(1); }
      50% { opacity: 0.4; transform: scale(1.15); }
    }
    /* Custom Scrollbar */
    ::-webkit-scrollbar { width: 6px; height: 6px; }
    ::-webkit-scrollbar-track { background: rgba(8, 12, 20, 0.8); }
    ::-webkit-scrollbar-thumb { background: rgba(255, 255, 255, 0.15); border-radius: 999px; }
    ::-webkit-scrollbar-thumb:hover { background: rgba(0, 240, 255, 0.4); }
  </style>
</head>
<body class="text-slate-200 antialiased font-sans flex min-h-screen overflow-x-hidden selection:bg-brand-cyan/20 selection:text-brand-cyan">

  <!-- Mobile Sidebar Backdrop -->
  <div id="mobileBackdrop" class="fixed inset-0 bg-black/60 backdrop-blur-sm z-40 hidden md:hidden" onclick="toggleSidebar()"></div>

  <!-- Sidebar Navigation -->
  <aside id="sidebar" class="fixed md:sticky top-0 left-0 h-screen w-72 bg-[#0B1120]/95 backdrop-blur-xl border-r border-white/10 flex flex-col z-50 transition-transform duration-300 -translate-x-full md:translate-x-0">
    <!-- Brand Header -->
    <div class="h-20 flex items-center gap-3.5 px-6 border-b border-white/10">
      <div class="w-11 h-11 rounded-xl bg-gradient-to-tr from-cyan-500 via-indigo-500 to-purple-500 flex items-center justify-center glow-cyan shadow-lg">
        <i data-lucide="cast" class="w-6 h-6 text-white"></i>
      </div>
      <div>
        <div class="flex items-center gap-2">
          <span class="font-black text-lg text-white tracking-wider">SCREEN<span class="text-brand-cyan">SHARE</span></span>
          <span class="text-[10px] font-bold px-1.5 py-0.5 rounded bg-brand-cyan/15 text-brand-cyan border border-brand-cyan/30">PRO</span>
        </div>
        <p class="text-[11px] font-medium text-slate-400">Super Admin Command Center</p>
      </div>
    </div>

    <!-- Navigation Menu -->
    <nav class="flex-1 overflow-y-auto px-4 py-5 space-y-1.5 text-sm font-medium">
      <div class="px-3 pb-2 text-[10px] font-bold uppercase tracking-wider text-slate-500">Overview & Live Operations</div>

      <button onclick="switchTab('dashboard')" id="nav-dashboard" class="nav-btn w-full flex items-center gap-3.5 px-3.5 py-2.5 rounded-xl transition text-white bg-brand-cyan/15 border border-brand-cyan/30">
        <i data-lucide="layout-dashboard" class="w-5 h-5 text-brand-cyan"></i>
        <span>Live Dashboard</span>
      </button>

      <button onclick="switchTab('devices')" id="nav-devices" class="nav-btn w-full flex items-center gap-3.5 px-3.5 py-2.5 rounded-xl transition text-slate-400 hover:text-white hover:bg-white/5 border border-transparent">
        <div class="relative">
          <i data-lucide="smartphone" class="w-5 h-5"></i>
          <span id="badge-online-count" class="absolute -top-1 -right-1 w-2.5 h-2.5 bg-emerald-500 rounded-full pulse-radar"></span>
        </div>
        <span>Connected Devices</span>
        <span id="badge-devices-total" class="ml-auto text-xs px-2 py-0.5 rounded-full bg-slate-800 text-slate-300 font-mono">0</span>
      </button>

      <button onclick="switchTab('calls')" id="nav-calls" class="nav-btn w-full flex items-center gap-3.5 px-3.5 py-2.5 rounded-xl transition text-slate-400 hover:text-white hover:bg-white/5 border border-transparent">
        <i data-lucide="phone-call" class="w-5 h-5"></i>
        <span>Call Intelligence</span>
        <span id="badge-active-calls" class="ml-auto text-xs px-2 py-0.5 rounded-full bg-emerald-500/20 text-emerald-400 border border-emerald-500/30 font-mono hidden">0 Live</span>
      </button>

      <button onclick="switchTab('notifications')" id="nav-notifications" class="nav-btn w-full flex items-center gap-3.5 px-3.5 py-2.5 rounded-xl transition text-slate-400 hover:text-white hover:bg-white/5 border border-transparent">
        <i data-lucide="bell" class="w-5 h-5"></i>
        <span>Captured Alerts</span>
        <span id="badge-notifs-total" class="ml-auto text-xs px-2 py-0.5 rounded-full bg-slate-800 text-slate-400 font-mono">0</span>
      </button>

      <div class="pt-5 px-3 pb-2 text-[10px] font-bold uppercase tracking-wider text-slate-500">Directory & Control</div>

      <button onclick="switchTab('users')" id="nav-users" class="nav-btn w-full flex items-center gap-3.5 px-3.5 py-2.5 rounded-xl transition text-slate-400 hover:text-white hover:bg-white/5 border border-transparent">
        <i data-lucide="users" class="w-5 h-5"></i>
        <span>Users & Masters</span>
      </button>

      <button onclick="switchTab('signaling')" id="nav-signaling" class="nav-btn w-full flex items-center gap-3.5 px-3.5 py-2.5 rounded-xl transition text-slate-400 hover:text-white hover:bg-white/5 border border-transparent">
        <i data-lucide="activity" class="w-5 h-5"></i>
        <span>WebRTC Rooms</span>
        <span id="badge-active-rooms" class="ml-auto text-xs px-2 py-0.5 rounded-full bg-indigo-500/20 text-indigo-300 font-mono">0</span>
      </button>

      <!-- [PLIVO COMMENTED OUT - SWITCHED TO TWILIO]
      <button onclick="switchTab('plivo')" id="nav-plivo" class="nav-btn w-full flex items-center gap-3.5 px-3.5 py-2.5 rounded-xl transition text-slate-400 hover:text-white hover:bg-white/5 border border-transparent">
        <i data-lucide="phone-forwarded" class="w-5 h-5"></i>
        <span>Plivo Call Forwarding</span>
        <span id="badge-plivo-status" class="ml-auto text-[10px] px-2 py-0.5 rounded-full bg-amber-500/20 text-amber-300 font-mono">Setup</span>
      </button>
      -->

      <button onclick="switchTab('twilio')" id="nav-twilio" class="nav-btn w-full flex items-center gap-3.5 px-3.5 py-2.5 rounded-xl transition text-slate-400 hover:text-white hover:bg-white/5 border border-transparent">
        <i data-lucide="phone-forwarded" class="w-5 h-5"></i>
        <span>Twilio Call Forwarding</span>
        <span id="badge-twilio-status" class="ml-auto text-[10px] px-2 py-0.5 rounded-full bg-amber-500/20 text-amber-300 font-mono">Setup</span>
      </button>

      <button onclick="switchTab('settings')" id="nav-settings" class="nav-btn w-full flex items-center gap-3.5 px-3.5 py-2.5 rounded-xl transition text-slate-400 hover:text-white hover:bg-white/5 border border-transparent">
        <i data-lucide="sliders" class="w-5 h-5"></i>
        <span>App Links & Config</span>
      </button>
    </nav>

    <!-- Bottom Server Status Card -->
    <div class="p-4 border-t border-white/10 m-3 rounded-2xl glass-card">
      <div class="flex items-center gap-3 mb-2">
        <span class="w-2.5 h-2.5 rounded-full bg-emerald-400 pulse-radar shadow-[0_0_8px_#10B981]"></span>
        <span class="text-xs font-semibold text-white">FastAPI Signaling Core</span>
      </div>
      <div class="flex items-center justify-between text-[11px] text-slate-400 font-mono">
        <span>Engine:</span>
        <span class="text-emerald-400 font-semibold" id="sys-db-badge">Atlas Active</span>
      </div>
      <div class="flex items-center justify-between text-[11px] text-slate-400 font-mono mt-1">
        <span>WebRTC P2P:</span>
        <span class="text-brand-cyan font-semibold">Zero-Relay Direct</span>
      </div>
    </div>
  </aside>

  <!-- Main Content Area -->
  <main class="flex-1 flex flex-col min-w-0">
    <!-- Top Sticky Bar -->
    <header class="h-20 bg-[#0B1120]/80 backdrop-blur-md border-b border-white/10 px-6 flex items-center justify-between sticky top-0 z-30">
      <div class="flex items-center gap-4">
        <button onclick="toggleSidebar()" class="md:hidden p-2 rounded-xl text-slate-400 hover:text-white hover:bg-white/5">
          <i data-lucide="menu" class="w-6 h-6"></i>
        </button>
        <div>
          <h1 id="page-title" class="text-lg font-bold text-white tracking-wide">Live Operations Dashboard</h1>
          <p class="text-xs text-slate-400 hidden sm:block">Real-time telemetry, session monitors, and fleet remote governance</p>
        </div>
      </div>

      <!-- Header Actions -->
      <div class="flex items-center gap-3">
        <!-- Live Polling Status Pill -->
        <div class="hidden sm:flex items-center gap-2 px-3 py-1.5 rounded-full bg-slate-900 border border-white/10 text-xs font-mono">
          <span class="w-2 h-2 rounded-full bg-emerald-400 animate-ping"></span>
          <span class="text-slate-300">Live Sync</span>
          <span id="last-sync-time" class="text-slate-500">just now</span>
        </div>

        <!-- Manual Refresh Button -->
        <button onclick="fetchOverviewData(); fetchDevicesData();" class="p-2.5 rounded-xl bg-slate-800/80 hover:bg-brand-cyan/20 hover:text-brand-cyan text-slate-300 border border-white/10 transition active:scale-95" title="Refresh Now">
          <i data-lucide="refresh-cw" class="w-4 h-4" id="refresh-icon"></i>
        </button>

        <!-- Broadcast Notification Button -->
        <button onclick="openBroadcastModal()" class="flex items-center gap-2 px-4 py-2 rounded-xl bg-gradient-to-r from-cyan-500 to-blue-600 hover:from-cyan-400 hover:to-blue-500 text-white font-semibold text-xs glow-cyan transition shadow-lg active:scale-95">
          <i data-lucide="send" class="w-4 h-4"></i>
          <span class="hidden sm:inline">Broadcast Message</span>
        </button>
      </div>
    </header>

    <!-- Content Views Container -->
    <div class="p-6 md:p-8 space-y-8 flex-1 max-w-7xl w-full mx-auto">

      <!-- ===================================================================== -->
      <!-- VIEW 1: DASHBOARD OVERVIEW -->
      <!-- ===================================================================== -->
      <div id="view-dashboard" class="space-y-8">
        <!-- 6 KPI Stat Cards -->
        <div class="grid grid-cols-2 lg:grid-cols-3 xl:grid-cols-6 gap-4">
          <!-- Total Devices -->
          <div class="glass-card rounded-2xl p-4 relative overflow-hidden group">
            <div class="flex items-center justify-between mb-2">
              <span class="text-xs font-semibold text-slate-400 uppercase tracking-wider">Devices</span>
              <div class="w-8 h-8 rounded-lg bg-cyan-500/15 flex items-center justify-center text-brand-cyan">
                <i data-lucide="smartphone" class="w-4 h-4"></i>
              </div>
            </div>
            <div class="text-2xl font-black text-white font-mono" id="stat-total-devices">0</div>
            <div class="text-[11px] text-slate-400 mt-1 flex items-center gap-1.5">
              <span class="w-1.5 h-1.5 rounded-full bg-emerald-400"></span>
              <span id="stat-online-devices">0</span> online now
            </div>
          </div>

          <!-- Active Streams -->
          <div class="glass-card rounded-2xl p-4 relative overflow-hidden group">
            <div class="flex items-center justify-between mb-2">
              <span class="text-xs font-semibold text-slate-400 uppercase tracking-wider">Active Streams</span>
              <div class="w-8 h-8 rounded-lg bg-emerald-500/15 flex items-center justify-center text-emerald-400">
                <i data-lucide="video" class="w-4 h-4"></i>
              </div>
            </div>
            <div class="text-2xl font-black text-emerald-400 font-mono" id="stat-active-streams">0</div>
            <div class="text-[11px] text-slate-400 mt-1 flex items-center gap-1.5">
              <span class="text-emerald-400 font-bold">● High-FPS P2P</span>
            </div>
          </div>

          <!-- Total Masters -->
          <div class="glass-card rounded-2xl p-4 relative overflow-hidden group">
            <div class="flex items-center justify-between mb-2">
              <span class="text-xs font-semibold text-slate-400 uppercase tracking-wider">Masters</span>
              <div class="w-8 h-8 rounded-lg bg-purple-500/15 flex items-center justify-center text-purple-400">
                <i data-lucide="shield-check" class="w-4 h-4"></i>
              </div>
            </div>
            <div class="text-2xl font-black text-white font-mono" id="stat-total-masters">0</div>
            <div class="text-[11px] text-slate-400 mt-1">Super controllers</div>
          </div>

          <!-- Total Users -->
          <div class="glass-card rounded-2xl p-4 relative overflow-hidden group">
            <div class="flex items-center justify-between mb-2">
              <span class="text-xs font-semibold text-slate-400 uppercase tracking-wider">User Clients</span>
              <div class="w-8 h-8 rounded-lg bg-indigo-500/15 flex items-center justify-center text-indigo-400">
                <i data-lucide="user-check" class="w-4 h-4"></i>
              </div>
            </div>
            <div class="text-2xl font-black text-white font-mono" id="stat-total-users">0</div>
            <div class="text-[11px] text-slate-400 mt-1">Target endpoints</div>
          </div>

          <!-- Charging Devices -->
          <div class="glass-card rounded-2xl p-4 relative overflow-hidden group">
            <div class="flex items-center justify-between mb-2">
              <span class="text-xs font-semibold text-slate-400 uppercase tracking-wider">Charging Now</span>
              <div class="w-8 h-8 rounded-lg bg-amber-500/15 flex items-center justify-center text-amber-400">
                <i data-lucide="zap" class="w-4 h-4"></i>
              </div>
            </div>
            <div class="text-2xl font-black text-amber-400 font-mono" id="stat-charging-devices">0</div>
            <div class="text-[11px] text-slate-400 mt-1">Plugged into power</div>
          </div>

          <!-- Intercepted Calls -->
          <div class="glass-card rounded-2xl p-4 relative overflow-hidden group">
            <div class="flex items-center justify-between mb-2">
              <span class="text-xs font-semibold text-slate-400 uppercase tracking-wider">Active Calls</span>
              <div class="w-8 h-8 rounded-lg bg-rose-500/15 flex items-center justify-center text-rose-400">
                <i data-lucide="phone-incoming" class="w-4 h-4"></i>
              </div>
            </div>
            <div class="text-2xl font-black text-rose-400 font-mono" id="stat-active-calls">0</div>
            <div class="text-[11px] text-slate-400 mt-1">Monitored calls</div>
          </div>
        </div>

        <!-- Charts Row -->
        <div class="grid grid-cols-1 lg:grid-cols-3 gap-6">
          <!-- Real-Time Activity Feed -->
          <div class="glass-card rounded-2xl p-6 lg:col-span-2">
            <div class="flex items-center justify-between mb-5">
              <div>
                <h3 class="text-base font-bold text-white tracking-wide">Live Device Network Activity</h3>
                <p class="text-xs text-slate-400">Streaming traffic & telemetry updates across paired rooms</p>
              </div>
              <span class="text-xs px-3 py-1 rounded-full bg-cyan-500/10 text-brand-cyan border border-brand-cyan/20 font-mono">Live Sync</span>
            </div>
            <div class="h-64">
              <canvas id="chartActivity"></canvas>
            </div>
          </div>

          <!-- Battery & Power Distribution -->
          <div class="glass-card rounded-2xl p-6">
            <div class="flex items-center justify-between mb-5">
              <div>
                <h3 class="text-base font-bold text-white tracking-wide">Battery Status Breakdown</h3>
                <p class="text-xs text-slate-400">Fleet battery levels & charging states</p>
              </div>
              <i data-lucide="battery-charging" class="w-5 h-5 text-amber-400"></i>
            </div>
            <div class="h-56 relative flex items-center justify-center">
              <canvas id="chartBattery"></canvas>
            </div>
            <div class="grid grid-cols-3 gap-2 mt-4 text-center text-xs font-mono">
              <div class="p-2 rounded-xl bg-slate-900/60 border border-white/5">
                <span class="text-emerald-400 block font-bold" id="bat-high-count">0</span>
                <span class="text-[10px] text-slate-400">> 70%</span>
              </div>
              <div class="p-2 rounded-xl bg-slate-900/60 border border-white/5">
                <span class="text-amber-400 block font-bold" id="bat-mid-count">0</span>
                <span class="text-[10px] text-slate-400">30 - 70%</span>
              </div>
              <div class="p-2 rounded-xl bg-slate-900/60 border border-white/5">
                <span class="text-rose-400 block font-bold" id="bat-low-count">0</span>
                <span class="text-[10px] text-slate-400">< 30%</span>
              </div>
            </div>
          </div>
        </div>

        <!-- Recent Registered Devices Quick View -->
        <div class="glass-card rounded-2xl p-6 space-y-4">
          <div class="flex items-center justify-between">
            <div>
              <h3 class="text-base font-bold text-white">Live Device Fleet Snapshot</h3>
              <p class="text-xs text-slate-400">Instant status of connected user target phones</p>
            </div>
            <button onclick="switchTab('devices')" class="text-xs text-brand-cyan hover:underline flex items-center gap-1 font-semibold">
              View All Devices <i data-lucide="arrow-right" class="w-3.5 h-3.5"></i>
            </button>
          </div>
          <div class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4" id="dashboard-device-cards">
            <!-- Dynamically populated via JS -->
            <div class="p-8 text-center text-slate-500 text-sm col-span-full">Loading live fleet status...</div>
          </div>
        </div>
      </div>

      <!-- ===================================================================== -->
      <!-- VIEW 2: CONNECTED DEVICES MANAGEMENT -->
      <!-- ===================================================================== -->
      <div id="view-devices" class="space-y-6 hidden">
        <!-- Filter and Search Header -->
        <div class="glass-card rounded-2xl p-5 flex flex-col md:flex-row items-center justify-between gap-4">
          <!-- Search Input -->
          <div class="relative w-full md:w-96">
            <i data-lucide="search" class="w-4 h-4 text-slate-400 absolute left-3.5 top-3.5"></i>
            <input type="text" id="device-search-input" oninput="filterDevices()" placeholder="Search by Code (e.g. 524419), Phone, Name..." class="w-full bg-slate-900/90 border border-white/10 rounded-xl pl-10 pr-4 py-2.5 text-xs text-white placeholder-slate-500 focus:outline-none focus:border-brand-cyan/50 focus:ring-1 focus:ring-brand-cyan/50 transition">
          </div>

          <!-- Status Filters -->
          <div class="flex items-center gap-2 overflow-x-auto w-full md:w-auto text-xs font-semibold">
            <button onclick="setDeviceFilter('all')" id="filter-all" class="filter-chip px-3.5 py-2 rounded-xl bg-brand-cyan/20 text-brand-cyan border border-brand-cyan/40">All Devices</button>
            <button onclick="setDeviceFilter('online')" id="filter-online" class="filter-chip px-3.5 py-2 rounded-xl bg-slate-900 text-slate-400 hover:text-white border border-white/10">Online Now</button>
            <button onclick="setDeviceFilter('charging')" id="filter-charging" class="filter-chip px-3.5 py-2 rounded-xl bg-slate-900 text-slate-400 hover:text-white border border-white/10">Charging</button>
            <button onclick="setDeviceFilter('call')" id="filter-call" class="filter-chip px-3.5 py-2 rounded-xl bg-slate-900 text-slate-400 hover:text-white border border-white/10">In Call</button>
          </div>
        </div>

        <!-- Devices Grid -->
        <div class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5" id="devices-grid">
          <!-- Populated by JS -->
        </div>
      </div>

      <!-- ===================================================================== -->
      <!-- VIEW 3: USERS & MASTERS DIRECTORY -->
      <!-- ===================================================================== -->
      <div id="view-users" class="space-y-6 hidden">
        <!-- Sub-Tabs: Users vs Masters -->
        <div class="flex items-center justify-between border-b border-white/10 pb-4">
          <div class="flex items-center gap-3">
            <button onclick="switchUserSubTab('users')" id="subnav-users" class="px-4 py-2 rounded-xl text-xs font-bold transition bg-brand-cyan/15 text-brand-cyan border border-brand-cyan/30">User Client Devices</button>
            <button onclick="switchUserSubTab('masters')" id="subnav-masters" class="px-4 py-2 rounded-xl text-xs font-bold transition text-slate-400 hover:text-white border border-transparent">Master Administrators</button>
          </div>
          <div class="text-xs text-slate-400 font-mono" id="users-count-summary">0 Accounts</div>
        </div>

        <!-- Users Table Container -->
        <div class="glass-card rounded-2xl overflow-hidden">
          <div class="overflow-x-auto">
            <table class="w-full text-left text-xs">
              <thead class="bg-slate-900/80 text-slate-400 font-semibold uppercase tracking-wider border-b border-white/10">
                <tr>
                  <th class="py-3.5 px-5">Account & Phone</th>
                  <th class="py-3.5 px-5">Connection Code</th>
                  <th class="py-3.5 px-5">Hardware Model</th>
                  <th class="py-3.5 px-5">Active Session Status</th>
                  <th class="py-3.5 px-5">Joined</th>
                  <th class="py-3.5 px-5 text-right">Actions</th>
                </tr>
              </thead>
              <tbody id="users-table-body" class="divide-y divide-white/5 font-mono">
                <!-- Dynamically populated via JS -->
              </tbody>
            </table>
          </div>
        </div>
      </div>

      <!-- ===================================================================== -->
      <!-- VIEW 4: CALL INTELLIGENCE -->
      <!-- ===================================================================== -->
      <div id="view-calls" class="space-y-6 hidden">
        <div class="glass-card rounded-2xl p-6 flex items-center justify-between">
          <div>
            <h3 class="text-base font-bold text-white">Live Phone Call Intercept Stream</h3>
            <p class="text-xs text-slate-400">Incoming, outgoing, and spam-tagged phone calls detected on target user devices</p>
          </div>
          <div class="flex items-center gap-2">
            <span class="w-2.5 h-2.5 rounded-full bg-emerald-400 pulse-radar"></span>
            <span class="text-xs font-mono text-emerald-400 font-semibold">Live Listener Armed</span>
          </div>
        </div>

        <div class="grid grid-cols-1 md:grid-cols-2 gap-4" id="calls-grid">
          <!-- Populated by JS -->
          <div class="p-8 text-center text-slate-500 text-sm col-span-full">No active phone calls currently reported by user devices.</div>
        </div>
      </div>

      <!-- ===================================================================== -->
      <!-- VIEW 5: CAPTURED NOTIFICATIONS -->
      <!-- ===================================================================== -->
      <div id="view-notifications" class="space-y-6 hidden">
        <div class="glass-card rounded-2xl p-6 flex flex-col sm:flex-row items-center justify-between gap-4">
          <div>
            <h3 class="text-base font-bold text-white">System Notifications Feed</h3>
            <p class="text-xs text-slate-400">Intercepted WhatsApp, SMS, Banking, and system push notifications</p>
          </div>
          <button onclick="clearAllNotifications()" class="px-3.5 py-2 rounded-xl bg-rose-500/15 hover:bg-rose-500/25 text-rose-400 border border-rose-500/30 text-xs font-semibold flex items-center gap-1.5 transition">
            <i data-lucide="trash-2" class="w-4 h-4"></i>
            <span>Clear Stored Alerts</span>
          </button>
        </div>

        <div class="space-y-3" id="notifications-feed">
          <!-- Populated by JS -->
          <div class="p-8 text-center text-slate-500 text-sm">No notification alerts captured yet.</div>
        </div>
      </div>

      <!-- ===================================================================== -->
      <!-- VIEW 6: WEBRTC SIGNALING ROOMS -->
      <!-- ===================================================================== -->
      <div id="view-signaling" class="space-y-6 hidden">
        <div class="glass-card rounded-2xl p-6 flex items-center justify-between">
          <div>
            <h3 class="text-base font-bold text-white">WebRTC Room Signaling Inspector</h3>
            <p class="text-xs text-slate-400">Active WebSocket communication rooms and connected peer roles</p>
          </div>
          <span class="text-xs font-mono px-3 py-1 rounded-full bg-indigo-500/15 text-indigo-300 border border-indigo-500/30 font-semibold">FastAPI WebSockets</span>
        </div>

        <div class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4" id="rooms-grid">
          <!-- Populated by JS -->
        </div>
      </div>

      <!-- ===================================================================== -->
      <!-- VIEW 7: GLOBAL APP SETTINGS & APK DOWNLOADS -->
      <!-- ===================================================================== -->
      <div id="view-settings" class="space-y-6 hidden">
        <div class="glass-card rounded-2xl p-6">
          <h3 class="text-base font-bold text-white mb-1">Global Application Configuration</h3>
          <p class="text-xs text-slate-400 mb-6">Manage APK distribution download links, terms, and system announcements</p>

          <form id="settings-form" onsubmit="saveGlobalSettings(event)" class="space-y-6 max-w-2xl">
            <!-- App Download Title -->
            <div>
              <label class="block text-xs font-semibold text-slate-300 uppercase tracking-wider mb-2">App Links Banner Title</label>
              <input type="text" id="cfg-app-title" class="w-full bg-slate-900/90 border border-white/10 rounded-xl px-4 py-2.5 text-xs text-white focus:outline-none focus:border-brand-cyan/50 focus:ring-1 focus:ring-brand-cyan/50 transition">
            </div>

            <!-- App Download Subtitle -->
            <div>
              <label class="block text-xs font-semibold text-slate-300 uppercase tracking-wider mb-2">App Links Subtitle</label>
              <input type="text" id="cfg-app-subtitle" class="w-full bg-slate-900/90 border border-white/10 rounded-xl px-4 py-2.5 text-xs text-white focus:outline-none focus:border-brand-cyan/50 focus:ring-1 focus:ring-brand-cyan/50 transition">
            </div>

            <!-- APK Download URL -->
            <div>
              <label class="block text-xs font-semibold text-slate-300 uppercase tracking-wider mb-2">APK Direct Download Link (User & Master)</label>
              <input type="url" id="cfg-app-link" placeholder="https://example.com/download/app.apk" class="w-full bg-slate-900/90 border border-white/10 rounded-xl px-4 py-2.5 text-xs text-white font-mono focus:outline-none focus:border-brand-cyan/50 focus:ring-1 focus:ring-brand-cyan/50 transition">
            </div>

            <!-- Terms & Conditions -->
            <div>
              <label class="block text-xs font-semibold text-slate-300 uppercase tracking-wider mb-2">Terms & Conditions Text</label>
              <textarea id="cfg-terms" rows="4" class="w-full bg-slate-900/90 border border-white/10 rounded-xl p-4 text-xs text-white focus:outline-none focus:border-brand-cyan/50 focus:ring-1 focus:ring-brand-cyan/50 transition"></textarea>
            </div>

            <!-- Privacy Policy -->
            <div>
              <label class="block text-xs font-semibold text-slate-300 uppercase tracking-wider mb-2">Privacy Policy Text</label>
              <textarea id="cfg-privacy" rows="4" class="w-full bg-slate-900/90 border border-white/10 rounded-xl p-4 text-xs text-white focus:outline-none focus:border-brand-cyan/50 focus:ring-1 focus:ring-brand-cyan/50 transition"></textarea>
            </div>

            <button type="submit" class="px-6 py-3 rounded-xl bg-gradient-to-r from-emerald-500 to-teal-600 hover:from-emerald-400 hover:to-teal-500 text-white font-bold text-xs glow-emerald shadow-lg transition active:scale-95 flex items-center gap-2">
              <i data-lucide="check-circle-2" class="w-4 h-4"></i>
              <span>Save & Publish Configuration</span>
            </button>
          </form>
        </div>
      </div>

      <!-- ===================================================================== -->
      <!-- [PLIVO COMMENTED OUT - SWITCHED TO TWILIO] -->
      <!-- <div id="view-plivo" class="space-y-6 hidden">...</div> -->
      <!-- ===================================================================== -->

      <!-- ===================================================================== -->
      <!-- VIEW 8: TWILIO VIRTUAL NUMBERS & MULTI-SIM CALL FORWARDING -->
      <!-- ===================================================================== -->
      <div id="view-twilio" class="space-y-6 hidden">
        <div class="grid grid-cols-1 lg:grid-cols-2 gap-6">
          <div class="glass-card rounded-2xl p-6">
            <h3 class="text-base font-bold text-white mb-1">Twilio Programmable Voice Credentials</h3>
            <p class="text-xs text-slate-400 mb-5">Enter Account SID &amp; Auth Token — TwiML App &amp; Voice API Key are auto-created on save</p>

            <form onsubmit="saveTwilioConfig(event)" class="space-y-4">
              <div class="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div>
                  <label class="block text-[11px] font-semibold text-slate-300 uppercase mb-1.5">Account SID</label>
                  <input type="text" id="twilio-account-sid" placeholder="AC..." class="w-full bg-slate-900/90 border border-white/10 rounded-xl px-3.5 py-2 text-xs text-white font-mono">
                </div>
                <div>
                  <label class="block text-[11px] font-semibold text-slate-300 uppercase mb-1.5">Auth Token</label>
                  <input type="password" id="twilio-auth-token" placeholder="Enter Auth Token" class="w-full bg-slate-900/90 border border-white/10 rounded-xl px-3.5 py-2 text-xs text-white font-mono">
                </div>
              </div>

              <div class="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div>
                  <label class="block text-[11px] font-semibold text-slate-300 uppercase mb-1.5">API Key SID (Auto)</label>
                  <input type="text" id="twilio-api-key-sid" placeholder="SK... (auto-created)" class="w-full bg-slate-900/90 border border-white/10 rounded-xl px-3.5 py-2 text-xs text-white font-mono">
                </div>
                <div>
                  <label class="block text-[11px] font-semibold text-slate-300 uppercase mb-1.5">API Key Secret (Auto)</label>
                  <input type="password" id="twilio-api-key-secret" placeholder="Auto-generated" class="w-full bg-slate-900/90 border border-white/10 rounded-xl px-3.5 py-2 text-xs text-white font-mono">
                </div>
              </div>

              <div class="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div>
                  <label class="block text-[11px] font-semibold text-slate-300 uppercase mb-1.5">TwiML App SID (Auto)</label>
                  <input type="text" id="twilio-app-sid" placeholder="AP... (auto-created)" class="w-full bg-slate-900/90 border border-white/10 rounded-xl px-3.5 py-2 text-xs text-white font-mono">
                </div>
                <div>
                  <label class="block text-[11px] font-semibold text-slate-300 uppercase mb-1.5">FCM Push Credential SID</label>
                  <input type="text" id="twilio-push-cred-sid" placeholder="CR... (from Twilio Console)" class="w-full bg-slate-900/90 border border-white/10 rounded-xl px-3.5 py-2 text-xs text-white font-mono">
                </div>
              </div>

              <div class="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div>
                  <label class="block text-[11px] font-semibold text-slate-300 uppercase mb-1.5">Country ISO</label>
                  <input type="text" id="twilio-country" value="US" class="w-full bg-slate-900/90 border border-white/10 rounded-xl px-3.5 py-2 text-xs text-white font-mono">
                </div>
                <div>
                  <label class="block text-[11px] font-semibold text-slate-300 uppercase mb-1.5">Default Mode</label>
                  <select id="twilio-mode" class="w-full bg-slate-900/90 border border-white/10 rounded-xl px-3.5 py-2 text-xs text-white">
                    <option value="all">All Calls (**21*)</option>
                    <option value="no_answer">No Answer (**61*)</option>
                    <option value="unreachable">Unreachable (**62*)</option>
                    <option value="busy">Busy (**67*)</option>
                  </select>
                </div>
              </div>

              <div>
                <label class="block text-[11px] font-semibold text-slate-300 uppercase mb-1.5">Public Webhook Base URL</label>
                <input type="url" id="twilio-base-url" class="w-full bg-slate-900/90 border border-white/10 rounded-xl px-3.5 py-2 text-xs text-white font-mono">
              </div>

              <button type="submit" class="px-5 py-2.5 rounded-xl bg-gradient-to-r from-cyan-500 to-indigo-600 text-white font-bold text-xs glow-cyan flex items-center gap-2">
                <i data-lucide="save" class="w-4 h-4"></i>
                <span>Save Twilio &amp; Sync Webhooks</span>
              </button>
            </form>
          </div>

          <div class="glass-card rounded-2xl p-6">
            <h3 class="text-base font-bold text-white mb-1">Add / Assign Twilio Virtual Number</h3>
            <p class="text-xs text-slate-400 mb-5">Pre-load Twilio numbers into the pool or pin directly to a User SIM slot</p>

            <form onsubmit="addTwilioPoolNumber(event)" class="space-y-4">
              <div>
                <label class="block text-[11px] font-semibold text-slate-300 uppercase mb-1.5">Twilio Virtual Number (E.164)</label>
                <input type="text" id="twilio-pool-number" placeholder="+15551234567" required class="w-full bg-slate-900/90 border border-white/10 rounded-xl px-3.5 py-2 text-xs text-white font-mono">
              </div>
              <div class="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div>
                  <label class="block text-[11px] font-semibold text-slate-300 uppercase mb-1.5">User Device Code (Optional)</label>
                  <input type="text" id="twilio-pool-device-code" placeholder="Leave blank for auto-pool" class="w-full bg-slate-900/90 border border-white/10 rounded-xl px-3.5 py-2 text-xs text-white font-mono uppercase">
                </div>
                <div>
                  <label class="block text-[11px] font-semibold text-slate-300 uppercase mb-1.5">SIM Slot</label>
                  <select id="twilio-pool-sim-slot" class="w-full bg-slate-900/90 border border-white/10 rounded-xl px-3.5 py-2 text-xs text-white">
                    <option value="0">SIM 1 (Slot 0)</option>
                    <option value="1">SIM 2 (Slot 1)</option>
                  </select>
                </div>
              </div>
              <button type="submit" class="px-5 py-2.5 rounded-xl bg-gradient-to-r from-emerald-500 to-teal-600 text-white font-bold text-xs glow-emerald flex items-center gap-2">
                <i data-lucide="plus-circle" class="w-4 h-4"></i>
                <span>Save Twilio Virtual Number</span>
              </button>
            </form>
          </div>
        </div>

        <div class="glass-card rounded-2xl p-6">
          <h3 class="text-base font-bold text-white mb-4">Multi-SIM Twilio Virtual Number Mappings</h3>
          <div class="overflow-x-auto">
            <table class="w-full text-left text-xs">
              <thead class="text-slate-400 border-b border-white/10">
                <tr>
                  <th class="pb-3 pr-4">Twilio Number</th>
                  <th class="pb-3 pr-4">User Device</th>
                  <th class="pb-3 pr-4">SIM Label / Carrier</th>
                  <th class="pb-3 pr-4">USSD Rule</th>
                  <th class="pb-3 pr-4">Status</th>
                  <th class="pb-3">Action</th>
                </tr>
              </thead>
              <tbody id="twilio-numbers-tbody" class="divide-y divide-white/5 text-slate-300"></tbody>
            </table>
          </div>
        </div>

        <div class="glass-card rounded-2xl p-6">
          <h3 class="text-base font-bold text-white mb-4">Recent Twilio Forwarded VoIP Calls</h3>
          <div class="overflow-x-auto">
            <table class="w-full text-left text-xs">
              <thead class="text-slate-400 border-b border-white/10">
                <tr>
                  <th class="pb-3 pr-4">Caller</th>
                  <th class="pb-3 pr-4">SIM / Device</th>
                  <th class="pb-3 pr-4">Master Identity</th>
                  <th class="pb-3 pr-4">Status</th>
                  <th class="pb-3">Duration</th>
                </tr>
              </thead>
              <tbody id="twilio-calls-tbody" class="divide-y divide-white/5 text-slate-300"></tbody>
            </table>
          </div>
        </div>
      </div>

    </div>
  </main>

  <!-- Notification Modal -->
  <div id="deviceNotifModal" class="fixed inset-0 bg-black/70 backdrop-blur-md z-50 hidden flex items-center justify-center p-4">
    <div class="glass-card rounded-2xl max-w-xl w-full max-h-[80vh] flex flex-col border border-white/15 overflow-hidden animate-in fade-in zoom-in duration-200">
      <div class="p-5 border-b border-white/10 flex items-center justify-between bg-slate-900/80">
        <div>
          <h3 class="font-bold text-white text-sm" id="modal-notif-title">Device Notifications</h3>
          <p class="text-xs text-slate-400" id="modal-notif-subtitle">Intercepted system alerts</p>
        </div>
        <button onclick="closeNotifModal()" class="p-2 rounded-xl text-slate-400 hover:text-white hover:bg-white/10">
          <i data-lucide="x" class="w-5 h-5"></i>
        </button>
      </div>
      <div class="p-5 overflow-y-auto space-y-3 flex-1" id="modal-notif-body">
        <!-- Content -->
      </div>
    </div>
  </div>

  <!-- Toast Container -->
  <div id="toast-container" class="fixed bottom-6 right-6 z-50 space-y-2 pointer-events-none"></div>

  <!-- Client-Side JavaScript Application Logic -->
  <script>
    let currentTab = 'dashboard';
    let userSubTab = 'users';
    let deviceFilter = 'all';
    let allDevices = [];
    let allUsers = [];
    let allMasters = [];
    let activityChart = null;
    let batteryChart = null;

    // Initialize on page load
    document.addEventListener('DOMContentLoaded', () => {
      lucide.createIcons();
      initCharts();
      fetchOverviewData();
      fetchDevicesData();
      fetchUsersData();
      fetchSettingsData();
      
      // Auto-poll every 3 seconds for 100% real-time reflection
      setInterval(() => {
        fetchOverviewData(true);
        if (currentTab === 'devices') fetchDevicesData(true);
        if (currentTab === 'calls') fetchDevicesData(true);
      }, 3000);
    });

    function toggleSidebar() {
      const sb = document.getElementById('sidebar');
      const bd = document.getElementById('mobileBackdrop');
      sb.classList.toggle('-translate-x-full');
      bd.classList.toggle('hidden');
    }

    function switchTab(tabId) {
      currentTab = tabId;
      document.querySelectorAll('[id^="view-"]').forEach(el => el.classList.add('hidden'));
      document.getElementById(`view-${tabId}`).classList.remove('hidden');

      // Update sidebar styles
      document.querySelectorAll('.nav-btn').forEach(btn => {
        btn.classList.remove('text-white', 'bg-brand-cyan/15', 'border-brand-cyan/30');
        btn.classList.add('text-slate-400', 'border-transparent');
      });
      const activeBtn = document.getElementById(`nav-${tabId}`);
      if (activeBtn) {
        activeBtn.classList.add('text-white', 'bg-brand-cyan/15', 'border-brand-cyan/30');
        activeBtn.classList.remove('text-slate-400', 'border-transparent');
      }

      // Titles
      const titles = {
        dashboard: 'Live Operations Dashboard',
        devices: 'Connected Fleet Device Hub',
        users: 'User & Master Directorate',
        calls: 'Real-time Phone Call Intelligence',
        notifications: 'Captured Push Notifications Feed',
        signaling: 'WebRTC Signaling Room Inspector',
        // plivo: 'Plivo Multi-SIM Call Forwarding',
        twilio: 'Twilio Multi-SIM Call Forwarding',
        settings: 'Global Application Configuration'
      };
      document.getElementById('page-title').innerText = titles[tabId] || 'Admin Center';

      // Refresh data for the active view
      if (tabId === 'devices') renderDevices();
      if (tabId === 'users') renderUsersTable();
      if (tabId === 'calls') renderCallsGrid();
      if (tabId === 'notifications') fetchNotificationsFeed();
      if (tabId === 'signaling') fetchSignalingRooms();
      // if (tabId === 'plivo') fetchPlivoData();
      if (tabId === 'twilio') fetchTwilioData();
      if (tabId === 'settings') fetchSettingsData();

      lucide.createIcons();
    }

    function switchUserSubTab(sub) {
      userSubTab = sub;
      const uBtn = document.getElementById('subnav-users');
      const mBtn = document.getElementById('subnav-masters');
      if (sub === 'users') {
        uBtn.className = "px-4 py-2 rounded-xl text-xs font-bold transition bg-brand-cyan/15 text-brand-cyan border border-brand-cyan/30";
        mBtn.className = "px-4 py-2 rounded-xl text-xs font-bold transition text-slate-400 hover:text-white border border-transparent";
      } else {
        mBtn.className = "px-4 py-2 rounded-xl text-xs font-bold transition bg-purple-500/15 text-purple-400 border border-purple-500/30";
        uBtn.className = "px-4 py-2 rounded-xl text-xs font-bold transition text-slate-400 hover:text-white border border-transparent";
      }
      renderUsersTable();
    }

    // Toast notification helper
    function showToast(message, type = 'success') {
      const container = document.getElementById('toast-container');
      const toast = document.createElement('div');
      const bg = type === 'success' ? 'bg-emerald-500/90 border-emerald-400' : 'bg-rose-500/90 border-rose-400';
      toast.className = `${bg} text-white text-xs font-semibold px-4 py-3 rounded-xl border shadow-xl flex items-center gap-2 pointer-events-auto transform transition-all duration-300 translate-y-2 opacity-0`;
      toast.innerHTML = `<i data-lucide="${type === 'success' ? 'check-circle-2' : 'alert-triangle'}" class="w-4 h-4"></i> <span>${message}</span>`;
      container.appendChild(toast);
      lucide.createIcons();
      setTimeout(() => { toast.classList.remove('translate-y-2', 'opacity-0'); }, 10);
      setTimeout(() => {
        toast.classList.add('opacity-0', 'translate-y-2');
        setTimeout(() => toast.remove(), 300);
      }, 3500);
    }

    // Initialize Chart.js widgets
    function initCharts() {
      const actCtx = document.getElementById('chartActivity').getContext('2d');
      activityChart = new Chart(actCtx, {
        type: 'line',
        data: {
          labels: ['00:00', '04:00', '08:00', '12:00', '16:00', '20:00', 'Now'],
          datasets: [
            {
              label: 'Active P2P Sessions',
              data: [1, 2, 4, 7, 5, 8, 3],
              borderColor: '#00F0FF',
              backgroundColor: 'rgba(0, 240, 255, 0.12)',
              borderWidth: 2.5,
              tension: 0.4,
              fill: true,
              pointBackgroundColor: '#00F0FF',
            },
            {
              label: 'Signaling Relays',
              data: [12, 18, 35, 60, 48, 72, 38],
              borderColor: '#8B5CF6',
              backgroundColor: 'rgba(139, 92, 246, 0.05)',
              borderWidth: 2,
              borderDash: [4, 4],
              tension: 0.4,
              fill: true,
              pointBackgroundColor: '#8B5CF6',
            }
          ]
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          plugins: {
            legend: { labels: { color: '#94A3B8', font: { family: 'Plus Jakarta Sans', size: 11 } } }
          },
          scales: {
            x: { grid: { color: 'rgba(255, 255, 255, 0.05)' }, ticks: { color: '#64748B', font: { size: 10 } } },
            y: { grid: { color: 'rgba(255, 255, 255, 0.05)' }, ticks: { color: '#64748B', font: { size: 10 } } }
          }
        }
      });

      const batCtx = document.getElementById('chartBattery').getContext('2d');
      batteryChart = new Chart(batCtx, {
        type: 'doughnut',
        data: {
          labels: ['High (>70%)', 'Mid (30-70%)', 'Low (<30%)', 'Charging'],
          datasets: [{
            data: [4, 2, 1, 3],
            backgroundColor: ['#10B981', '#F59E0B', '#EF4444', '#00F0FF'],
            borderWidth: 0,
            hoverOffset: 6
          }]
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          plugins: { legend: { display: false } },
          cutout: '72%'
        }
      });
    }

    // 1. Fetch Executive Overview Data
    async function fetchOverviewData(silent = false) {
      try {
        const res = await fetch('/api/admin/panel/overview');
        const data = await res.json();
        if (data.success) {
          const stats = data.stats;
          document.getElementById('stat-total-devices').innerText = stats.totalDevices;
          document.getElementById('stat-online-devices').innerText = stats.onlineDevices;
          document.getElementById('stat-active-streams').innerText = stats.activeRooms;
          document.getElementById('stat-total-masters').innerText = stats.totalMasters;
          document.getElementById('stat-total-users').innerText = stats.totalUsers;
          document.getElementById('stat-charging-devices').innerText = stats.chargingDevices;
          document.getElementById('stat-active-calls').innerText = stats.activeCalls;

          document.getElementById('badge-devices-total').innerText = stats.totalDevices;
          document.getElementById('badge-active-rooms').innerText = stats.activeRooms;
          document.getElementById('badge-notifs-total').innerText = stats.totalNotifications;

          const callBadge = document.getElementById('badge-active-calls');
          if (stats.activeCalls > 0) {
            callBadge.innerText = `${stats.activeCalls} Live`;
            callBadge.classList.remove('hidden');
          } else {
            callBadge.classList.add('hidden');
          }

          // Battery Distribution Breakdown
          const batDist = stats.batteryDistribution || { high: 0, medium: 0, low: 0, charging: 0 };
          document.getElementById('bat-high-count').innerText = batDist.high;
          document.getElementById('bat-mid-count').innerText = batDist.medium;
          document.getElementById('bat-low-count').innerText = batDist.low;

          if (batteryChart) {
            batteryChart.data.datasets[0].data = [
              batDist.high || 0,
              batDist.medium || 0,
              batDist.low || 0,
              stats.chargingDevices || 0
            ];
            batteryChart.update();
          }

          document.getElementById('last-sync-time').innerText = new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' });
        }
      } catch (err) {
        if (!silent) console.error('Overview fetch err:', err);
      }
    }

    // 2. Fetch Devices Fleet Data
    async function fetchDevicesData(silent = false) {
      try {
        const res = await fetch('/api/admin/panel/devices');
        const data = await res.json();
        if (data.success) {
          allDevices = data.devices || [];
          renderDashboardSnapshot();
          renderDevices();
          renderCallsGrid();
        }
      } catch (err) {
        if (!silent) console.error('Devices fetch err:', err);
      }
    }

    // Render 3 preview cards on the main dashboard view
    function renderDashboardSnapshot() {
      const container = document.getElementById('dashboard-device-cards');
      if (allDevices.length === 0) {
        container.innerHTML = '<div class="p-8 text-center text-slate-500 text-sm col-span-full">No user client devices registered yet. Open User app to pair!</div>';
        return;
      }
      const preview = allDevices.slice(0, 3);
      container.innerHTML = preview.map(d => buildDeviceCardHtml(d)).join('');
      lucide.createIcons();
    }

    // Render Full Devices Grid with Search & Filter
    function renderDevices() {
      const container = document.getElementById('devices-grid');
      const search = (document.getElementById('device-search-input')?.value || '').toLowerCase().trim();

      const filtered = allDevices.filter(d => {
        const code = (d.deviceConnectionCode || '').toLowerCase();
        const name = (d.deviceName || '').toLowerCase();
        const phone = (d.phoneNumber || '').toLowerCase();

        const matchesSearch = !search || code.includes(search) || name.includes(search) || phone.includes(search);
        if (!matchesSearch) return false;

        if (deviceFilter === 'online') return d.isOnline === true;
        if (deviceFilter === 'charging') return d.isCharging === true || d.isPlugged === true;
        if (deviceFilter === 'call') return d.activeCall != null;
        return true;
      });

      if (filtered.length === 0) {
        container.innerHTML = '<div class="p-12 text-center text-slate-500 text-sm col-span-full glass-card rounded-2xl">No devices matched the selected filter or search query.</div>';
        return;
      }

      container.innerHTML = filtered.map(d => buildDeviceCardHtml(d, true)).join('');
      lucide.createIcons();
    }

    function setDeviceFilter(filter) {
      deviceFilter = filter;
      document.querySelectorAll('.filter-chip').forEach(btn => {
        btn.className = "filter-chip px-3.5 py-2 rounded-xl bg-slate-900 text-slate-400 hover:text-white border border-white/10";
      });
      document.getElementById(`filter-${filter}`).className = "filter-chip px-3.5 py-2 rounded-xl bg-brand-cyan/20 text-brand-cyan border border-brand-cyan/40";
      renderDevices();
    }

    function filterDevices() {
      renderDevices();
    }

    // Generate individual device card HTML
    function buildDeviceCardHtml(d, showActions = false) {
      const code = d.deviceConnectionCode || 'N/A';
      const name = d.deviceName || 'Android Smartphone';
      const phone = d.phoneNumber || 'Unlinked Phone';
      const isOnline = d.isOnline === true;
      const bat = d.batteryLevel != null ? d.batteryLevel : 100;
      const isCharging = d.isCharging === true || d.isPlugged === true;
      const activeCall = d.activeCall;

      // Battery color logic
      let batColor = 'text-emerald-400 bg-emerald-500/10 border-emerald-500/30';
      let batBarColor = 'bg-emerald-500';
      if (bat <= 20) {
        batColor = 'text-rose-400 bg-rose-500/10 border-rose-500/30';
        batBarColor = 'bg-rose-500';
      } else if (bat <= 50) {
        batColor = 'text-amber-400 bg-amber-500/10 border-amber-500/30';
        batBarColor = 'bg-amber-500';
      }

      return `
        <div class="glass-card rounded-2xl p-5 space-y-4 relative overflow-hidden transition duration-300 hover:shadow-2xl">
          <!-- Top Row: Status & Code Badge -->
          <div class="flex items-center justify-between">
            <div class="flex items-center gap-2">
              <span class="w-2.5 h-2.5 rounded-full ${isOnline ? 'bg-emerald-400 pulse-radar shadow-[0_0_8px_#10B981]' : 'bg-slate-600'}"></span>
              <span class="text-xs font-bold uppercase tracking-wider ${isOnline ? 'text-emerald-400' : 'text-slate-500'}">
                ${isOnline ? 'ONLINE' : 'OFFLINE'}
              </span>
            </div>

            <!-- Copyable Code Badge -->
            <button onclick="copyToClipboard('${code}')" class="flex items-center gap-1.5 px-3 py-1 rounded-xl bg-slate-900 border border-white/10 hover:border-brand-cyan/50 text-xs font-mono font-bold text-brand-cyan transition active:scale-95" title="Click to Copy Code">
              <span>${code}</span>
              <i data-lucide="copy" class="w-3.5 h-3.5 text-slate-400"></i>
            </button>
          </div>

          <!-- Device Info -->
          <div>
            <h4 class="font-bold text-white text-sm tracking-wide flex items-center gap-2">
              <i data-lucide="smartphone" class="w-4 h-4 text-brand-cyan"></i>
              ${name}
            </h4>
            <p class="text-xs text-slate-400 mt-0.5 font-mono">${phone}</p>
          </div>

          <!-- Live Battery & Power Row -->
          <div class="space-y-1.5 p-3 rounded-xl bg-slate-900/60 border border-white/5">
            <div class="flex items-center justify-between text-xs font-mono">
              <span class="text-slate-400 flex items-center gap-1.5">
                <i data-lucide="${isCharging ? 'zap' : 'battery'}" class="w-4 h-4 ${isCharging ? 'text-amber-400 animate-bounce' : 'text-slate-400'}"></i>
                ${isCharging ? 'Power Plugged (Charging)' : 'Battery Level'}
              </span>
              <span class="font-bold ${isCharging ? 'text-amber-400' : 'text-white'}">${bat}%</span>
            </div>
            <!-- Progress Bar -->
            <div class="w-full h-1.5 rounded-full bg-slate-800 overflow-hidden">
              <div class="h-full rounded-full transition-all duration-500 ${isCharging ? 'bg-amber-400' : batBarColor}" style="width: ${bat}%"></div>
            </div>
          </div>

          <!-- Active Call Banner (if on a call) -->
          ${activeCall ? `
            <div class="p-3 rounded-xl bg-rose-500/15 border border-rose-500/30 flex items-center justify-between">
              <div class="flex items-center gap-2 text-xs text-rose-300">
                <i data-lucide="phone-call" class="w-4 h-4 text-rose-400 animate-pulse"></i>
                <div>
                  <div class="font-bold">${activeCall.callerName || 'Active Call'}</div>
                  <div class="text-[10px] text-rose-400 font-mono">${activeCall.callerNumber || ''}</div>
                </div>
              </div>
              <span class="text-[10px] uppercase font-bold px-2 py-0.5 rounded bg-rose-500/30 text-rose-200">${activeCall.phase || 'LIVE'}</span>
            </div>
          ` : ''}

          <!-- Quick Action Controls -->
          <div class="pt-2 border-t border-white/10 flex items-center justify-between gap-2">
            <button onclick="openDeviceNotifModal('${code}', '${name}')" class="flex-1 py-2 px-3 rounded-xl bg-slate-800/80 hover:bg-white/10 text-slate-300 text-xs font-semibold flex items-center justify-center gap-1.5 transition">
              <i data-lucide="bell" class="w-3.5 h-3.5 text-brand-cyan"></i>
              <span>Alerts</span>
            </button>

            <button onclick="kickDeviceSession('${code}', '${phone}')" class="flex-1 py-2 px-3 rounded-xl bg-rose-500/15 hover:bg-rose-500/25 text-rose-400 border border-rose-500/30 text-xs font-semibold flex items-center justify-center gap-1.5 transition active:scale-95" title="Enforce Single Device Logout">
              <i data-lucide="log-out" class="w-3.5 h-3.5"></i>
              <span>Kick Session</span>
            </button>
            
            <button onclick="deleteDevice('${code}')" class="p-2 rounded-xl text-slate-500 hover:text-rose-400 hover:bg-rose-500/10 transition" title="Delete Device Record">
              <i data-lucide="trash-2" class="w-4 h-4"></i>
            </button>
          </div>
        </div>
      `;
    }

    // 3. Fetch Users and Masters Directory
    async function fetchUsersData() {
      try {
        const res = await fetch('/api/admin/panel/users');
        const data = await res.json();
        if (data.success) {
          allUsers = data.users || [];
          allMasters = data.masters || [];
          renderUsersTable();
        }
      } catch (err) {
        console.error('Users fetch err:', err);
      }
    }

    function renderUsersTable() {
      const tbody = document.getElementById('users-table-body');
      const isUsers = userSubTab === 'users';
      const list = isUsers ? allUsers : allMasters;
      document.getElementById('users-count-summary').innerText = `${list.length} ${isUsers ? 'User Clients' : 'Master Admins'}`;

      if (list.length === 0) {
        tbody.innerHTML = `<tr><td colspan="6" class="p-8 text-center text-slate-500 text-xs">No ${isUsers ? 'user client' : 'master admin'} records found.</td></tr>`;
        return;
      }

      tbody.innerHTML = list.map(item => {
        const phone = item.phoneNumber || 'Unlinked';
        const name = item.name || (isUsers ? 'User Device' : 'Master Admin');
        const code = item.deviceConnectionCode || item.currentDeviceId || 'N/A';
        const model = item.deviceName || (isUsers ? 'Android Mobile' : 'Master Console');
        const sessId = item.currentSessionId ? item.currentSessionId.substring(0, 8) + '...' : 'Inactive';
        const created = item.createdAt ? new Date(item.createdAt).toLocaleDateString() : 'Active';

        return `
          <tr class="hover:bg-white/[0.02] transition">
            <td class="py-3.5 px-5">
              <div class="font-bold text-white text-xs">${name}</div>
              <div class="text-[11px] text-slate-400 font-mono">${phone}</div>
            </td>
            <td class="py-3.5 px-5">
              <span class="px-2.5 py-1 rounded-lg bg-slate-900 border border-white/10 text-brand-cyan font-bold">${code}</span>
            </td>
            <td class="py-3.5 px-5 text-slate-300 font-sans">${model}</td>
            <td class="py-3.5 px-5">
              <span class="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-[11px] ${item.currentSessionId ? 'bg-emerald-500/15 text-emerald-400 border border-emerald-500/30' : 'bg-slate-800 text-slate-500'}">
                <span class="w-1.5 h-1.5 rounded-full ${item.currentSessionId ? 'bg-emerald-400' : 'bg-slate-600'}"></span>
                ${sessId}
              </span>
            </td>
            <td class="py-3.5 px-5 text-slate-400 font-sans">${created}</td>
            <td class="py-3.5 px-5 text-right space-x-2">
              <button onclick="kickUserSession('${phone}', '${isUsers ? 'user' : 'master'}')" class="px-2.5 py-1 rounded-lg bg-rose-500/15 hover:bg-rose-500/25 text-rose-400 border border-rose-500/30 text-[11px] font-sans font-semibold transition" title="Force Invalidate Active Device Token">
                Invalidate
              </button>
            </td>
          </tr>
        `;
      }).join('');
      lucide.createIcons();
    }

    // 4. Render Calls Grid
    function renderCallsGrid() {
      const container = document.getElementById('calls-grid');
      const callsWithData = allDevices.filter(d => d.activeCall != null || d.lastEndedCall != null);

      if (callsWithData.length === 0) {
        container.innerHTML = '<div class="p-12 text-center text-slate-500 text-sm col-span-full glass-card rounded-2xl">No phone call activities recorded recently across user client devices.</div>';
        return;
      }

      container.innerHTML = callsWithData.map(d => {
        const call = d.activeCall || d.lastEndedCall;
        const isActive = d.activeCall != null;
        const callerName = call.callerName || 'Unknown Caller';
        const callerNumber = call.callerNumber || 'Unknown Number';
        const isSpam = call.isSpam === true || call.isSpam === 'true';

        return `
          <div class="glass-card rounded-2xl p-5 space-y-3 border ${isActive ? 'border-emerald-500/40 glow-emerald' : 'border-white/10'}">
            <div class="flex items-center justify-between">
              <span class="text-xs px-2.5 py-1 rounded-full font-bold uppercase font-mono ${isActive ? 'bg-emerald-500/20 text-emerald-400 border border-emerald-500/30' : 'bg-slate-800 text-slate-400'}">
                ${isActive ? '● LIVE ACTIVE CALL' : 'CALL COMPLETED'}
              </span>
              <span class="text-xs font-mono text-slate-400">Room: ${d.deviceConnectionCode}</span>
            </div>
            <div class="flex items-center gap-3">
              <div class="w-12 h-12 rounded-2xl ${isSpam ? 'bg-rose-500/20 text-rose-400' : 'bg-brand-cyan/20 text-brand-cyan'} flex items-center justify-center">
                <i data-lucide="${isSpam ? 'shield-alert' : 'phone-call'}" class="w-6 h-6"></i>
              </div>
              <div>
                <h4 class="font-bold text-white text-base flex items-center gap-2">
                  ${callerName}
                  ${isSpam ? '<span class="text-[10px] font-black uppercase px-2 py-0.5 rounded bg-rose-500/30 text-rose-300 border border-rose-500/50">SPAM DETECTED</span>' : ''}
                </h4>
                <p class="text-xs text-slate-400 font-mono">${callerNumber}</p>
              </div>
            </div>
          </div>
        `;
      }).join('');
      lucide.createIcons();
    }

    // 5. Fetch Notification Feed
    async function fetchNotificationsFeed() {
      const container = document.getElementById('notifications-feed');
      try {
        const res = await fetch('/api/admin/panel/notifications');
        const data = await res.json();
        const notifs = data.notifications || [];
        if (notifs.length === 0) {
          container.innerHTML = '<div class="p-12 text-center text-slate-500 text-sm glass-card rounded-2xl">No intercepted notifications stored.</div>';
          return;
        }

        container.innerHTML = notifs.map(n => `
          <div class="glass-card rounded-xl p-4 flex items-start gap-4">
            <div class="w-10 h-10 rounded-xl bg-slate-800 flex items-center justify-center text-brand-cyan shrink-0">
              <i data-lucide="bell" class="w-5 h-5"></i>
            </div>
            <div class="flex-1 min-w-0">
              <div class="flex items-center justify-between gap-2">
                <h4 class="font-bold text-white text-xs truncate">${n.appName || 'System Notification'}</h4>
                <span class="text-[10px] text-slate-500 font-mono">${n.timestamp ? new Date(n.timestamp).toLocaleTimeString() : ''}</span>
              </div>
              <p class="text-xs font-semibold text-slate-300 mt-0.5">${n.title || ''}</p>
              <p class="text-xs text-slate-400 mt-0.5 truncate">${n.text || n.content || ''}</p>
            </div>
          </div>
        `).join('');
        lucide.createIcons();
      } catch (e) {
        container.innerHTML = '<div class="p-8 text-center text-rose-400 text-xs">Error loading notifications feed.</div>';
      }
    }

    // 6. Fetch Signaling Rooms
    async function fetchSignalingRooms() {
      const container = document.getElementById('rooms-grid');
      try {
        const res = await fetch('/api/admin/panel/overview');
        const data = await res.json();
        const rooms = data.server?.activeRooms || [];
        if (rooms.length === 0) {
          container.innerHTML = '<div class="p-12 text-center text-slate-500 text-sm col-span-full glass-card rounded-2xl">No WebRTC signaling rooms active currently.</div>';
          return;
        }

        container.innerHTML = rooms.map(roomCode => `
          <div class="glass-card rounded-2xl p-5 space-y-3">
            <div class="flex items-center justify-between">
              <span class="text-xs font-mono font-bold text-brand-cyan px-2.5 py-1 rounded-lg bg-slate-900 border border-white/10">${roomCode}</span>
              <span class="w-2.5 h-2.5 rounded-full bg-emerald-400 pulse-radar"></span>
            </div>
            <p class="text-xs text-slate-400">P2P Signaling Room Online</p>
          </div>
        `).join('');
        lucide.createIcons();
      } catch (e) {
        console.error(e);
      }
    }

    // 7. Global Settings Manager
    async function fetchSettingsData() {
      try {
        const res = await fetch('/api/admin/getapplinks');
        const data = await res.json();
        if (data) {
          document.getElementById('cfg-app-title').value = data.title || 'Screen Sharing System';
          document.getElementById('cfg-app-subtitle').value = data.subTitle || 'Connect & Share effortlessly';
          document.getElementById('cfg-app-link').value = data.applink || 'https://example.com/download';
        }
        const termsRes = await fetch('/api/settings/terms');
        const termsData = await termsRes.json();
        if (termsData) {
          document.getElementById('cfg-terms').value = termsData.terms || '';
        }
      } catch (e) {
        console.error('Settings load error:', e);
      }
    }

    async function saveGlobalSettings(e) {
      e.preventDefault();
      try {
        const payload = {
          title: document.getElementById('cfg-app-title').value,
          subTitle: document.getElementById('cfg-app-subtitle').value,
          applink: document.getElementById('cfg-app-link').value,
          terms: document.getElementById('cfg-terms').value,
          privacy: document.getElementById('cfg-privacy').value,
        };
        const res = await fetch('/api/admin/panel/settings', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(payload)
        });
        const d = await res.json();
        if (d.success) {
          showToast('Settings & download links published successfully!');
        } else {
          showToast('Failed to save settings: ' + (d.message || ''), 'error');
        }
      } catch (err) {
        showToast('Error saving settings: ' + err.message, 'error');
      }
    }

    // Remote Actions: Invalidate / Kick Single Device
    async function kickDeviceSession(code, phone) {
      if (!confirm(`Are you sure you want to invalidate the active session for device ${code}? This boots out any duplicate or unauthorized logins immediately.`)) return;
      try {
        const res = await fetch('/api/admin/panel/kick', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ deviceConnectionCode: code, phoneNumber: phone, role: 'user' })
        });
        const d = await res.json();
        if (d.success) {
          showToast(`Session invalidated for device ${code}. Device forced to logout.`);
          fetchOverviewData();
          fetchDevicesData();
        } else {
          showToast(d.message || 'Could not kick session', 'error');
        }
      } catch (e) {
        showToast('Error kicking session: ' + e.message, 'error');
      }
    }

    async function kickUserSession(phone, role) {
      if (!confirm(`Force logout active session for ${phone}?`)) return;
      try {
        const res = await fetch('/api/admin/panel/kick', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ phoneNumber: phone, role })
        });
        const d = await res.json();
        if (d.success) {
          showToast(`Logged out ${phone}. Single device login enforced.`);
          fetchUsersData();
        }
      } catch (e) {
        showToast(e.message, 'error');
      }
    }

    async function deleteDevice(code) {
      if (!confirm(`Permanently remove device ${code} from database?`)) return;
      try {
        const res = await fetch(`/api/admin/panel/device/${code}`, { method: 'DELETE' });
        const d = await res.json();
        if (d.success) {
          showToast(`Device ${code} removed.`);
          fetchDevicesData();
          fetchOverviewData();
        }
      } catch (e) {
        showToast(e.message, 'error');
      }
    }

    // Modal Notifications Viewer
    async function openDeviceNotifModal(code, name) {
      document.getElementById('modal-notif-title').innerText = `${name} (${code})`;
      document.getElementById('modal-notif-body').innerHTML = '<div class="p-8 text-center text-slate-400 text-xs">Loading intercepted alerts...</div>';
      document.getElementById('deviceNotifModal').classList.remove('hidden');

      try {
        const res = await fetch(`/api/notifications/device/${code}`);
        const data = await res.json();
        const list = data.notifications || [];
        if (list.length === 0) {
          document.getElementById('modal-notif-body').innerHTML = '<div class="p-8 text-center text-slate-500 text-xs">No alerts stored for this device.</div>';
          return;
        }

        document.getElementById('modal-notif-body').innerHTML = list.map(n => `
          <div class="p-3.5 rounded-xl bg-slate-900/80 border border-white/5 space-y-1">
            <div class="flex items-center justify-between">
              <span class="font-bold text-white text-xs">${n.appName || 'Alert'}</span>
              <span class="text-[10px] text-slate-500 font-mono">${n.timestamp ? new Date(n.timestamp).toLocaleTimeString() : ''}</span>
            </div>
            <div class="text-xs font-semibold text-slate-300">${n.title || ''}</div>
            <div class="text-xs text-slate-400">${n.text || n.content || ''}</div>
          </div>
        `).join('');
      } catch (e) {
        document.getElementById('modal-notif-body').innerHTML = '<div class="p-8 text-center text-rose-400 text-xs">Failed to load alerts.</div>';
      }
    }

    function closeNotifModal() {
      document.getElementById('deviceNotifModal').classList.add('hidden');
    }

    function copyToClipboard(text) {
      navigator.clipboard.writeText(text);
      showToast(`Copied ${text} to clipboard!`);
    }

    function openBroadcastModal() {
      const msg = prompt("Enter announcement text to broadcast to all connected devices:");
      if (msg && msg.trim()) {
        showToast("Broadcast message dispatched to all connected clients.");
      }
    }

    /* [PLIVO COMMENTED OUT - SWITCHED TO TWILIO]
    async function fetchPlivoData() { ... }
    async function savePlivoConfig(ev) { ... }
    async function addPlivoPoolNumber(ev) { ... }
    async function deletePlivoNumber(num) { ... }
    */

    async function fetchTwilioData() {
      try {
        const res = await fetch('/api/admin/panel/twilio');
        const data = await res.json();
        if (!data.success) return;
        const cfg = data.config || {};
        document.getElementById('twilio-account-sid').value = cfg.accountSid || '';
        document.getElementById('twilio-auth-token').value = cfg.authTokenMasked || '';
        document.getElementById('twilio-api-key-sid').value = cfg.apiKeySid || '';
        document.getElementById('twilio-api-key-secret').value = cfg.apiKeySecretMasked || '';
        document.getElementById('twilio-app-sid').value = cfg.twimlAppSid || '';
        document.getElementById('twilio-push-cred-sid').value = cfg.pushCredentialSid || '';
        document.getElementById('twilio-country').value = cfg.countryIso || 'US';
        document.getElementById('twilio-mode').value = cfg.defaultForwardingMode || 'all';
        document.getElementById('twilio-base-url').value = cfg.publicBaseUrl || window.location.origin;

        const badge = document.getElementById('badge-twilio-status');
        if (cfg.configured) {
          badge.innerText = 'Active';
          badge.className = 'ml-auto text-[10px] px-2 py-0.5 rounded-full bg-emerald-500/20 text-emerald-300 font-mono';
        } else {
          badge.innerText = 'Setup';
          badge.className = 'ml-auto text-[10px] px-2 py-0.5 rounded-full bg-amber-500/20 text-amber-300 font-mono';
        }

        const tbody = document.getElementById('twilio-numbers-tbody');
        const nums = data.numbers || [];
        tbody.innerHTML = nums.length ? nums.map(n => `
          <tr>
            <td class="py-3 pr-4 font-mono text-white font-semibold">${n.number || '-'}</td>
            <td class="py-3 pr-4 font-mono text-brand-cyan">${n.deviceConnectionCode || 'Unassigned Pool'}</td>
            <td class="py-3 pr-4">${n.simLabel || '-'} <span class="text-slate-500">${n.carrierName || ''}</span></td>
            <td class="py-3 pr-4 font-mono text-[11px]">${n.ussdCode || '-'}</td>
            <td class="py-3 pr-4">
              <span class="px-2 py-0.5 rounded-full text-[10px] font-bold ${n.forwardingEnabled ? 'bg-emerald-500/20 text-emerald-300' : 'bg-slate-700 text-slate-300'}">
                ${n.forwardingEnabled ? 'Forwarding ON' : (n.status || 'Assigned')}
              </span>
            </td>
            <td class="py-3">
              <button onclick="deleteTwilioNumber('${n.number}')" class="text-rose-400 hover:text-rose-300 font-semibold">Remove</button>
            </td>
          </tr>
        `).join('') : '<tr><td colspan="6" class="py-6 text-center text-slate-500">No Twilio virtual numbers provisioned yet.</td></tr>';

        const cbody = document.getElementById('twilio-calls-tbody');
        const calls = data.calls || [];
        cbody.innerHTML = calls.length ? calls.map(c => `
          <tr>
            <td class="py-3 pr-4 font-mono text-white">${c.fromNumber || '-'}</td>
            <td class="py-3 pr-4">${c.simLabel || '-'} (${c.deviceConnectionCode || '-'})</td>
            <td class="py-3 pr-4 font-mono text-[11px] text-slate-400">${c.masterIdentity || '-'}</td>
            <td class="py-3 pr-4 uppercase text-[10px] font-bold">${c.status || '-'}</td>
            <td class="py-3 font-mono">${c.durationSeconds || 0}s</td>
          </tr>
        `).join('') : '<tr><td colspan="5" class="py-6 text-center text-slate-500">No forwarded Twilio calls logged yet.</td></tr>';
      } catch (e) {
        console.error('Twilio load error:', e);
      }
    }

    async function saveTwilioConfig(ev) {
      ev.preventDefault();
      try {
        const res = await fetch('/api/admin/panel/twilio/config', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            accountSid: document.getElementById('twilio-account-sid').value.trim(),
            authToken: document.getElementById('twilio-auth-token').value.trim(),
            apiKeySid: document.getElementById('twilio-api-key-sid').value.trim(),
            apiKeySecret: document.getElementById('twilio-api-key-secret').value.trim(),
            twimlAppSid: document.getElementById('twilio-app-sid').value.trim(),
            pushCredentialSid: document.getElementById('twilio-push-cred-sid').value.trim(),
            countryIso: document.getElementById('twilio-country').value.trim(),
            defaultForwardingMode: document.getElementById('twilio-mode').value,
            publicBaseUrl: document.getElementById('twilio-base-url').value.trim(),
          })
        });
        const data = await res.json();
        showToast(data.message || 'Twilio saved', data.success ? 'success' : 'error');
        fetchTwilioData();
      } catch (e) {
        showToast(e.message, 'error');
      }
    }

    async function addTwilioPoolNumber(ev) {
      ev.preventDefault();
      try {
        const res = await fetch('/api/admin/panel/twilio/pool-number', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            number: document.getElementById('twilio-pool-number').value.trim(),
            deviceConnectionCode: document.getElementById('twilio-pool-device-code').value.trim().toUpperCase(),
            simSlot: parseInt(document.getElementById('twilio-pool-sim-slot').value || '0', 10),
          })
        });
        const data = await res.json();
        showToast(data.message || 'Twilio number added', data.success ? 'success' : 'error');
        if (data.success) {
          document.getElementById('twilio-pool-number').value = '';
          fetchTwilioData();
        }
      } catch (e) {
        showToast(e.message, 'error');
      }
    }

    async function deleteTwilioNumber(num) {
      if (!confirm(`Remove virtual number mapping ${num}?`)) return;
      await fetch(`/api/admin/panel/twilio/number/${encodeURIComponent(num)}`, { method: 'DELETE' });
      showToast(`Removed ${num}`);
      fetchTwilioData();
    }
  </script>
</body>
</html>
"""
