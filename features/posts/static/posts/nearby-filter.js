document.addEventListener("DOMContentLoaded", function () {

    const form = document.getElementById("gathering-search-form");

    if (!form) return;

    const radius = document.getElementById("nearby-radius");
    const latitude = document.getElementById("search-latitude");
    const longitude = document.getElementById("search-longitude");
    const status = document.getElementById("nearby-location-status");

    let locationReady = false;

    form.addEventListener("submit", function (event) {

        const submitter = event.submitter;

        // Allow ordinary search and saved preferences
        if (
            !radius ||
            radius.value === "0" ||
            (submitter && submitter.value === "default") ||
            locationReady
        ) {
            return;
        }

        event.preventDefault();

        if (!navigator.geolocation) {
            status.textContent =
                "Your browser does not support location services.";
            return;
        }

        status.textContent = "Getting your current location...";

        navigator.geolocation.getCurrentPosition(
            function (position) {

                latitude.value = position.coords.latitude;
                longitude.value = position.coords.longitude;

                locationReady = true;

                status.textContent = "Location found. Searching...";

                form.requestSubmit(submitter || undefined);

            },

            function () {

                status.textContent =
                    "Unable to access your location. Allow location access or select Any distance.";

            },

            {
                enableHighAccuracy: false,
                timeout: 15000,
                maximumAge: 300000
            }
        );

    });

});

<script src="{% static 'posts/nearby-filter.js' %}?v=3" defer></script>