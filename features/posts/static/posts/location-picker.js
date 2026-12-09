document.addEventListener("DOMContentLoaded", function () {

    const locationButton = document.getElementById(
        "use-current-gathering-location"
    );

    const latitudeInput = document.getElementById("id_latitude");
    const longitudeInput = document.getElementById("id_longitude");

    const status = document.getElementById(
        "location-picker-status"
    );

    if (!locationButton || !latitudeInput || !longitudeInput || !status) {
        return;
    }

    function showSuccess() {
        status.textContent = "✓ Location successfully attached!";
        status.className = "location-success";

        locationButton.textContent = "📍 Update My Location";
    }

    // Restore saved location when editing an existing post
    if (latitudeInput.value !== "" && longitudeInput.value !== "") {
        showSuccess();
    }

    locationButton.addEventListener("click", function () {

        if (!navigator.geolocation) {
            status.textContent =
                "Your browser does not support location services.";

            status.className = "location-error";
            return;
        }

        status.textContent = "Getting your location...";
        status.className = "location-loading";

        locationButton.disabled = true;

        navigator.geolocation.getCurrentPosition(
            function (position) {

                latitudeInput.value =
                    position.coords.latitude.toFixed(6);

                longitudeInput.value =
                    position.coords.longitude.toFixed(6);

                showSuccess();

                locationButton.disabled = false;

            },

            function (error) {

                if (error.code === 1) {
                    status.textContent =
                        "Location permission denied. Please allow location access in your browser.";
                } else {
                    status.textContent =
                        "Unable to retrieve your location. Please try again.";
                }

                status.className = "location-error";

                locationButton.disabled = false;

            },

            {
                enableHighAccuracy: false,
                timeout: 15000,
                maximumAge: 0
            }
        );

    });

});
