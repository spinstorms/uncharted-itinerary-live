/* StayOdds Web Trip Navigation & "+ Add to Trip" integration across all stayodds.com pages */
(function () {
  var STORAGE_KEY = 'stayodds_web_trips_v1';

  function loadStore() {
    try {
      var raw = localStorage.getItem(STORAGE_KEY);
      if (raw) {
        var parsed = JSON.parse(raw);
        if (parsed && Array.isArray(parsed.trips)) return parsed;
      }
    } catch (_) {}
    return { activeId: null, trips: [] };
  }

  function saveStore(store) {
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(store));
    } catch (_) {}
  }

  function activeTrip(store) {
    if (!store.trips.length) return null;
    return store.trips.find(function (t) { return t.id === store.activeId; }) || store.trips[0];
  }

  function totalStops(store) {
    var t = activeTrip(store);
    return t && Array.isArray(t.hotelIds) ? t.hotelIds.length : 0;
  }

  function refreshNavBadge() {
    var n = totalStops(loadStore());
    document.querySelectorAll('.so-trips-count').forEach(function (el) {
      el.textContent = n > 0 ? ' (' + n + ')' : '';
    });
  }

  function injectNavLink() {
    var isTripsPage = /\/trips\/?$/.test(location.pathname);
    var actions = document.querySelector('.site-header .header-actions');
    if (actions && !actions.querySelector('.nav-trips-pill')) {
      var pill = document.createElement('a');
      pill.href = '/trips/';
      pill.className = 'nav-trips-pill' + (isTripsPage ? ' active' : '');
      pill.innerHTML = '<span>🧳 Plan Trip</span><span class="so-trips-count"></span>';
      actions.insertBefore(pill, actions.firstChild);
    }
    var mobNav = document.querySelector('#mobileNav');
    if (mobNav && !mobNav.querySelector('a[href="/trips/"]')) {
      var ma = document.createElement('a');
      ma.href = '/trips/';
      if (isTripsPage) ma.className = 'active';
      ma.innerHTML = 'Trip Builder<span class="so-trips-count"></span>';
      mobNav.insertBefore(ma, mobNav.firstChild);
    }
    refreshNavBadge();
  }

  function injectHotelPageButton() {
    var m = location.pathname.match(/\/stayodds\/([^/]+)\/?$/);
    if (!m) return;
    var hotelId = decodeURIComponent(m[1]);
    var host = document.querySelector('.so2-actions-secondary') || document.querySelector('.so2-actions');
    if (!host || document.querySelector('.so-trip-add-btn')) return;

    var btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'so-trip-add-btn';

    function syncBtn() {
      var store = loadStore();
      var trip = activeTrip(store);
      var inTrip = Boolean(trip && trip.hotelIds.indexOf(hotelId) !== -1);
      btn.classList.toggle('in-trip', inTrip);
      btn.innerHTML = inTrip ? '✓ In My Trip' : '+ Add to Trip';
    }

    btn.addEventListener('click', function () {
      var store = loadStore();
      var trip = activeTrip(store);
      if (!trip) {
        trip = {
          id: 'trip-' + Date.now(),
          name: 'My Luxury Trip',
          month: 0,
          startDate: '',
          hotelIds: [],
          nightsByHotel: {},
          rateByHotel: {},
          legsByPair: {},
        };
        store.trips.unshift(trip);
        store.activeId = trip.id;
      }
      var idx = trip.hotelIds.indexOf(hotelId);
      if (idx === -1) {
        trip.hotelIds.push(hotelId);
        if (!trip.nightsByHotel[hotelId]) trip.nightsByHotel[hotelId] = 3;
      } else {
        trip.hotelIds.splice(idx, 1);
      }
      saveStore(store);
      syncBtn();
      refreshNavBadge();
    });

    syncBtn();
    host.appendChild(btn);
  }

  function init() {
    injectNavLink();
    injectHotelPageButton();
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else {
    init();
  }
  window.addEventListener('storage', refreshNavBadge);
})();
