document.addEventListener("DOMContentLoaded", function () {

    const form = document.getElementById(
        "nearby-location-form"
    );

    if (!form) return;

    const actionInput = document.getElementById(
        "nearby-action"
    );

    const latitudeInput = document.getElementById(
        "nearby-latitude"
    );

    const longitudeInput = document.getElementById(
        "nearby-longitude"
    );

    const locationButton = document.getElementById(
        "use-nearby-location"
    );

    const clearButton = document.getElementById(
        "clear-nearby-location"
    );

    const status = document.getElementById(
        "nearby-location-status"
    );

    // Get current browser location
    locationButton.addEventListener("click", function () {

        if (!navigator.geolocation) {

            status.textContent =
                "Your browser does not support location services.";

            return;
        }

        status.textContent = "Finding your location...";

        locationButton.disabled = true;

        navigator.geolocation.getCurrentPosition(
            function (position) {

                latitudeInput.value =
                    position.coords.latitude;

                longitudeInput.value =
                    position.coords.longitude;

                actionInput.value = "set_location";

                status.textContent =
                    "Location found! Finding nearby gatherings...";

                form.submit();

            },

            function () {

                status.textContent =
                    "Unable to access your location. Please enable location permissions.";

                locationButton.disabled = false;

            },

            {
                enableHighAccuracy: false,
                timeout: 10000,
                maximumAge: 300000
            }
        );

    });

    // Clear saved location
    if (clearButton) {

        clearButton.addEventListener("click", function () {

            actionInput.value = "clear_location";

            form.submit();

        });

    }

});