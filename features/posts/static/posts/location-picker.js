document.addEventListener("DOMContentLoaded", function () {

    const mapElement = document.getElementById(
        "gathering-location-map"
    );

    if (!mapElement || typeof L === "undefined") {
        return;
    }

    const latitudeInput = document.getElementById("id_latitude");
    const longitudeInput = document.getElementById("id_longitude");

    const locationButton = document.getElementById(
        "use-current-gathering-location"
    );

    const status = document.getElementById(
        "location-picker-status"
    );

    const hasSavedLocation =
        mapElement.dataset.lat !== "" &&
        mapElement.dataset.lng !== "";

    const savedLatitude = Number(mapElement.dataset.lat);
    const savedLongitude = Number(mapElement.dataset.lng);

    // Default map location: UIUC, Urbana
    const defaultCenter = [40.109, -88.227];

    const startingCenter = hasSavedLocation
        ? [savedLatitude, savedLongitude]
        : defaultCenter;

    const map = L.map(mapElement).setView(
        startingCenter,
        hasSavedLocation ? 16 : 13
    );

    L.tileLayer(
        "https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png",
        {
            maxZoom: 19,
            attribution:
                '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
        }
    ).addTo(map);

    let marker = null;

    function selectLocation(latitude, longitude) {

        if (marker) {
            marker.setLatLng([latitude, longitude]);
        } else {
            marker = L.marker([
                latitude,
                longitude
            ]).addTo(map);
        }

        latitudeInput.value = latitude.toFixed(6);
        longitudeInput.value = longitude.toFixed(6);

        status.textContent =
            "Location selected! You can move the pin by clicking somewhere else on the map.";
    }

    // Restore existing pin when editing a gathering
    if (
        hasSavedLocation &&
        Number.isFinite(savedLatitude) &&
        Number.isFinite(savedLongitude)
    ) {
        selectLocation(savedLatitude, savedLongitude);
    }

    // Allow users to click the map to place a pin
    map.on("click", function (event) {

        selectLocation(
            event.latlng.lat,
            event.latlng.lng
        );

    });

    // Use browser geolocation
    locationButton.addEventListener("click", function () {

        if (!navigator.geolocation) {

            status.textContent =
                "Your browser does not support location services.";

            return;
        }

        status.textContent = "Getting your location...";

        locationButton.disabled = true;

        navigator.geolocation.getCurrentPosition(

            function (position) {

                const latitude = position.coords.latitude;
                const longitude = position.coords.longitude;

                map.setView(
                    [latitude, longitude],
                    16
                );

                selectLocation(latitude, longitude);

                locationButton.disabled = false;

            },

            function (error) {

                status.textContent =
                    "Unable to access your location. Please allow location permissions or select a pin manually.";

                locationButton.disabled = false;

            },

            {
                enableHighAccuracy: false,
                timeout: 10000,
                maximumAge: 300000
            }

        );

    });

});