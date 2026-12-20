
// Blanket Run — Frontend application

// Use the same-origin development proxy for API requests.
const DONATIONS_URL = "/api/donations";

// Collection point and inventory API endpoints.
const COLLECTION_POINTS_URL = "/api/collection-points";
const INVENTORY_URL = "/api/collection-points/inventory";

// Collection point form elements.
const collectionPointForm = document.getElementById("collection-point-form");
const collectionPointSubmit = document.getElementById("collection-point-submit");
const collectionPointMessage = document.getElementById("collection-point-message");

// Inventory form elements.
const inventoryForm = document.getElementById("inventory-form");
const inventorySubmit = document.getElementById("inventory-submit");
const inventoryMessage = document.getElementById("inventory-message");
const inventoryCollectionPoint = document.getElementById("inventory-collection-point");

// Collection point listing elements.
const collectionPointCount = document.getElementById("collection-point-count");
const collectionPointList = document.getElementById("collection-point-list");
const refreshCollectionPointsButton =
    document.getElementById("refresh-collection-points");

const form = document.getElementById("donation-form");
const submitButton = document.getElementById("submit-button");
const formMessage = document.getElementById("form-message");
const donationList = document.getElementById("donation-list");
const donationCount = document.getElementById("donation-count");
const refreshButton = document.getElementById("refresh-button");

// Volunteer pickup API endpoints.
const CLAIM_PICKUP_URL = "/api/donations/claim";
const COMPLETE_PICKUP_URL = "/api/donations/collect";

// Volunteer controls.
const volunteerNameInput = document.getElementById("volunteer-name");
const volunteerMessage = document.getElementById("volunteer-message");

// Remember volunteer name during the current browser session.
const VOLUNTEER_SESSION_KEY = "blanketRunVolunteerName";

volunteerNameInput.value =
    sessionStorage.getItem(VOLUNTEER_SESSION_KEY) || "";

// Volunteer dashboard elements.
const availablePickupCount =
    document.getElementById("available-pickup-count");

const myActivePickupCount =
    document.getElementById("my-active-pickup-count");

const myCompletedPickupCount =
    document.getElementById("my-completed-pickup-count");

const donationFilter =
    document.getElementById("donation-filter");


// Display a form message.
function showMessage(message, type = "success") {
    formMessage.textContent = message;
    formMessage.style.color =
        type === "error" ? "#b42318" : "#285748";
}


// Create a donation card safely using textContent.

function createDonationCard(donation) {
    const card = document.createElement("article");
    card.className = "donation-card";

    const tag = document.createElement("span");
    tag.className = "donation-tag";
    tag.textContent = donation.condition === "new"
        ? "Brand new"
        : "Good condition";

    const title = document.createElement("h3");
    const quantity = Number(donation.quantity) || 0;
    const item = String(donation.item_type || "item");

    title.textContent =
        `${quantity} ${item}${quantity === 1 ? "" : "s"}`;

    const location = document.createElement("p");
    location.textContent =
        `Location: ${donation.location || "Not provided"}`;

    const currentStatus = donation.status || "available";

    const statusLabels = {
        available: "Available",
        claimed: "Claimed",
        collected: "Collected"
    };

    const statusClass = ["available", "claimed", "collected"]
        .includes(currentStatus)
        ? currentStatus
        : "unknown";

    const status = document.createElement("span");
    status.className = `pickup-status pickup-status-${statusClass}`;
    status.textContent =
        statusLabels[currentStatus] || `Status: ${currentStatus}`;

    card.append(tag, title, location, status);

    if (donation.notes) {
        const notes = document.createElement("p");
        notes.textContent = `Note: ${donation.notes}`;
        card.appendChild(notes);
    }

    if (donation.created_at) {
        const date = document.createElement("p");
        const parsedDate = new Date(donation.created_at);

        date.textContent = Number.isNaN(parsedDate.getTime())
            ? ""
            : `Registered: ${parsedDate.toLocaleDateString()}`;

        card.appendChild(date);
    }

    // Show the appropriate volunteer action.
    if (currentStatus === "available") {
        const claimButton = document.createElement("button");
        claimButton.type = "button";
        claimButton.className = "primary-button";
        claimButton.textContent = "Claim pickup";

    claimButton.addEventListener("click", () => {
        claimPickup(donation.id, claimButton);
    });

        card.appendChild(claimButton);

    } else if (currentStatus === "claimed") {
        const claimedBy = document.createElement("p");
        claimedBy.textContent =
            `Claimed by: ${donation.claimed_by || "Unknown volunteer"}`;

        card.appendChild(claimedBy);

        if (
            donation.claimed_by &&
            donation.claimed_by === volunteerNameInput.value.trim()
        ) {
            const completeButton = document.createElement("button");
            completeButton.type = "button";
            completeButton.className = "primary-button";
            completeButton.textContent = "Mark as collected";

            completeButton.addEventListener("click", () => {
                completePickup(donation.id, completeButton);
            });

            card.appendChild(completeButton);
        }

    } else if (currentStatus === "collected") {
        const completedMessage = document.createElement("p");
        completedMessage.textContent = "Pickup completed successfully.";
        card.appendChild(completedMessage);
    }

    return card;
}



// Claim an available donation for a volunteer.
async function claimPickup(donationId, button) {
    const volunteerName = volunteerNameInput.value.trim();

    if (!volunteerName) {
        volunteerMessage.textContent =
            "Please enter your volunteer name first.";
        volunteerMessage.style.color = "#b42318";
        volunteerNameInput.focus();
        return;
    }

    const originalLabel = button.textContent;

    button.disabled = true;
    button.textContent = "Claiming...";

    try {
        const response = await fetch(CLAIM_PICKUP_URL, {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify({
                donation_id: donationId,
                volunteer_name: volunteerName
            })
        });

        const result = await response.json();

        if (!response.ok) {
            throw new Error(result.error || "Unable to claim pickup.");
        }

        volunteerMessage.textContent =
            "Pickup claimed successfully! You can now complete this pickup.";

        volunteerMessage.style.color = "#285748";

        await loadDonations();

    } catch (error) {
        console.error("Pickup claim failed:", error);

        volunteerMessage.textContent =
            error.message || "Unable to claim pickup. Please try again.";

        volunteerMessage.style.color = "#b42318";

    } finally {
        button.disabled = false;
        button.textContent = originalLabel;
    }
}


// Mark a claimed donation as collected.

async function completePickup(donationId, button) {
    const volunteerName = volunteerNameInput.value.trim();

    if (!volunteerName) {
        volunteerMessage.textContent =
            "Please enter your volunteer name first.";
        volunteerMessage.style.color = "#b42318";
        volunteerNameInput.focus();
        return;
    }

    const originalLabel = button.textContent;

    button.disabled = true;
    button.textContent = "Completing...";

    try {
        const response = await fetch(COMPLETE_PICKUP_URL, {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify({
                donation_id: donationId,
                volunteer_name: volunteerName
            })
        });

        const result = await response.json();

        if (!response.ok) {
            throw new Error(
                result.error || "Unable to complete pickup."
            );
        }

        volunteerMessage.textContent =
            "Pickup completed successfully! Thank you for volunteering.";

        volunteerMessage.style.color = "#285748";

        await loadDonations();

    } catch (error) {
        console.error("Pickup completion failed:", error);

        volunteerMessage.textContent =
            error.message || "Unable to complete pickup. Please try again.";

        volunteerMessage.style.color = "#b42318";

    } finally {
        button.disabled = false;
        button.textContent = originalLabel;
    }
}



// Save volunteer name and refresh dashboard when it changes.
volunteerNameInput.addEventListener("change", () => {
    const volunteerName = volunteerNameInput.value.trim();

    if (volunteerName) {
        sessionStorage.setItem(
            VOLUNTEER_SESSION_KEY,
            volunteerName
        );
    } else {
        sessionStorage.removeItem(VOLUNTEER_SESSION_KEY);
    }

    loadDonations();
});




// Load donations and update the page.
async function loadDonations() {
    donationList.replaceChildren();

    const loadingMessage = document.createElement("p");
    loadingMessage.className = "loading-message";
    loadingMessage.textContent = "Loading community donations...";
    donationList.appendChild(loadingMessage);

    try {
        const response = await fetch(DONATIONS_URL);

        if (!response.ok) {
            throw new Error(`Server returned status ${response.status}`);
        }

        const data = await response.json();

        const donations = Array.isArray(data.donations)
            ? data.donations
            : [];

        
        // Calculate volunteer dashboard statistics.
        const currentVolunteer = volunteerNameInput.value.trim();

        const availableDonations = donations.filter(
            donation => (donation.status || "available") === "available"
        );

        const myActiveDonations = currentVolunteer
            ? donations.filter(
                donation =>
                    donation.status === "claimed" &&
                    donation.claimed_by === currentVolunteer
            )
            : [];

        const myCompletedDonations = currentVolunteer
            ? donations.filter(
                donation =>
                    donation.status === "collected" &&
                    donation.claimed_by === currentVolunteer
            )
            : [];

        availablePickupCount.textContent =
            availableDonations.length;

        myActivePickupCount.textContent =
            myActiveDonations.length;

        myCompletedPickupCount.textContent =
            myCompletedDonations.length;


        // Calculate impact statistics.
        const blanketQuantity = donations
            .filter(item => item.item_type === "blanket")
            .reduce((total, item) => total + (Number(item.quantity) || 0), 0);

        const jacketQuantity = donations
            .filter(item => item.item_type === "jacket")
            .reduce((total, item) => total + (Number(item.quantity) || 0), 0);

        document.getElementById("total-donations").textContent =
            donations.length;

        document.getElementById("blanket-count").textContent =
            blanketQuantity;

        document.getElementById("jacket-count").textContent =
            jacketQuantity;

        donationCount.textContent =
            `${donations.length} contribution${donations.length === 1 ? "" : "s"} registered`;

        // Display donation cards.
        donationList.replaceChildren();

        if (donations.length === 0) {
            const emptyMessage = document.createElement("p");
            emptyMessage.className = "empty-message";
            emptyMessage.textContent =
                "No donations yet. Be the first to share some warmth!";

            donationList.appendChild(emptyMessage);
            return;
        }

        
        // Apply the selected donation filter.
        const selectedFilter = donationFilter.value;
        let visibleDonations = donations;

        if (selectedFilter === "available") {
            visibleDonations = donations.filter(
                donation =>
                    (donation.status || "available") === "available"
            );

        } else if (selectedFilter === "mine-active") {
            visibleDonations = currentVolunteer
                ? donations.filter(
                    donation =>
                        donation.status === "claimed" &&
                        donation.claimed_by === currentVolunteer
                )
                : [];

        } else if (selectedFilter === "mine-completed") {
            visibleDonations = currentVolunteer
                ? donations.filter(
                    donation =>
                        donation.status === "collected" &&
                        donation.claimed_by === currentVolunteer
                )
                : [];
        }

        // Display filtered donation cards.
        donationList.replaceChildren();


        if (visibleDonations.length === 0) {
            const emptyMessage = document.createElement("p");
            emptyMessage.className = "empty-message";

            if (!currentVolunteer &&
                ["mine-active", "mine-completed"].includes(selectedFilter)) {

                emptyMessage.textContent =
                    "Enter your volunteer name to view your pickups.";

            } else if (selectedFilter === "available") {

                emptyMessage.textContent =
                    "No available pickups right now. Please check back later.";

            } else if (selectedFilter === "mine-active") {

                emptyMessage.textContent =
                    "You have no active pickups. Explore available donations to claim one.";

            } else if (selectedFilter === "mine-completed") {

                emptyMessage.textContent =
                    "You haven't completed any pickups yet. Your completed pickups will appear here.";

            } else {

                emptyMessage.textContent =
                    "No donations have been registered yet. Be the first to share some warmth!";
            }

            donationList.appendChild(emptyMessage);
            return;
        }


        visibleDonations.forEach(donation => {
            donationList.appendChild(createDonationCard(donation));
        });


    } catch (error) {
        console.error("Unable to load donations:", error);

        donationList.replaceChildren();

        const errorMessage = document.createElement("p");
        errorMessage.className = "empty-message";
        errorMessage.textContent =
            "We couldn't load donations. Please try refreshing.";

        donationList.appendChild(errorMessage);
        donationCount.textContent = "Unable to load donations";
    }
}



// Create a collection point card safely using textContent.
function createCollectionPointCard(point) {
    const card = document.createElement("article");
    card.className = "donation-card";

    const tag = document.createElement("span");
    tag.className = "donation-tag";
    tag.textContent = "Collection point";

    const title = document.createElement("h3");
    title.textContent = point.name || "Unnamed collection point";

    const location = document.createElement("p");
    location.textContent = `Location: ${point.location || "Not provided"}`;

    const blankets = document.createElement("p");
    blankets.textContent =
        `Blankets available: ${Number(point.blankets_available) || 0}`;

    const jackets = document.createElement("p");
    jackets.textContent =
        `Jackets available: ${Number(point.jackets_available) || 0}`;

    card.append(tag, title, location, blankets, jackets);

    return card;
}


// Load collection points and update the page.
async function loadCollectionPoints() {
    collectionPointList.replaceChildren();

    const loadingMessage = document.createElement("p");
    loadingMessage.className = "loading-message";
    loadingMessage.textContent = "Loading collection points...";
    collectionPointList.appendChild(loadingMessage);

    try {
        const response = await fetch(COLLECTION_POINTS_URL);

        if (!response.ok) {
            throw new Error(`Server returned status ${response.status}`);
        }

        const data = await response.json();

        const points = Array.isArray(data.collection_points)
            ? data.collection_points
            : [];

        collectionPointCount.textContent =
            `${points.length} collection point${points.length === 1 ? "" : "s"} registered`;

        // Preserve the currently selected collection point when refreshing.
        const previousSelection = inventoryCollectionPoint.value;

        inventoryCollectionPoint.replaceChildren();

        const placeholder = document.createElement("option");
        placeholder.value = "";
        placeholder.textContent = points.length
            ? "Choose a collection point"
            : "No collection points available";

        inventoryCollectionPoint.appendChild(placeholder);

        points.forEach(point => {
            const option = document.createElement("option");
            option.value = point.id;
            option.textContent = `${point.name} — ${point.location}`;
            inventoryCollectionPoint.appendChild(option);
        });

        // Restore the selection if that collection point still exists.
        if (points.some(point => point.id === previousSelection)) {
            inventoryCollectionPoint.value = previousSelection;
        }

        collectionPointList.replaceChildren();

        if (points.length === 0) {
            const emptyMessage = document.createElement("p");
            emptyMessage.className = "empty-message";
            emptyMessage.textContent =
                "No collection points yet. Register the first one above.";

            collectionPointList.appendChild(emptyMessage);
            return;
        }

        points.forEach(point => {
            collectionPointList.appendChild(
                createCollectionPointCard(point)
            );
        });

    } catch (error) {
        console.error("Unable to load collection points:", error);

        collectionPointList.replaceChildren();

        const errorMessage = document.createElement("p");
        errorMessage.className = "empty-message";
        errorMessage.textContent =
            "We couldn't load collection points. Please try refreshing.";

        collectionPointList.appendChild(errorMessage);
        collectionPointCount.textContent =
            "Unable to load collection points";

        inventoryCollectionPoint.replaceChildren();

        const option = document.createElement("option");
        option.value = "";
        option.textContent = "Unable to load collection points";
        inventoryCollectionPoint.appendChild(option);
    }
}


// Register a new collection point.
collectionPointForm.addEventListener("submit", async (event) => {
    event.preventDefault();

    const formData = new FormData(collectionPointForm);

    const collectionPoint = {
        name: String(formData.get("name") || "").trim(),
        location: String(formData.get("location") || "").trim()
    };

    if (!collectionPoint.name || !collectionPoint.location) {
        collectionPointMessage.textContent =
            "Please enter both the name and location.";
        collectionPointMessage.style.color = "#b42318";
        return;
    }

    collectionPointSubmit.disabled = true;
    collectionPointSubmit.textContent = "Registering...";

    collectionPointMessage.textContent =
        "Registering collection point...";
    collectionPointMessage.style.color = "#285748";

    try {
        const response = await fetch(COLLECTION_POINTS_URL, {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify(collectionPoint)
        });

        const result = await response.json();

        if (!response.ok) {
            throw new Error(
                result.error || "Unable to register collection point."
            );
        }

        collectionPointForm.reset();

        collectionPointMessage.textContent =
            "Collection point registered successfully!";

        collectionPointMessage.style.color = "#285748";

        await loadCollectionPoints();

    } catch (error) {
        console.error("Collection point registration failed:", error);

        collectionPointMessage.textContent =
            error.message || "Something went wrong. Please try again.";

        collectionPointMessage.style.color = "#b42318";

    } finally {
        collectionPointSubmit.disabled = false;
        collectionPointSubmit.textContent = "Register collection point";
    }
});


// Receive inventory at a collection point.
inventoryForm.addEventListener("submit", async (event) => {
    event.preventDefault();

    const formData = new FormData(inventoryForm);

    const inventory = {
        collection_point_id: String(
            formData.get("collection_point_id") || ""
        ).trim(),
        item_type: String(formData.get("item_type") || "").trim(),
        quantity: Number(formData.get("quantity"))
    };

    if (
        !inventory.collection_point_id ||
        !["blanket", "jacket"].includes(inventory.item_type) ||
        !Number.isInteger(inventory.quantity) ||
        inventory.quantity < 1 ||
        inventory.quantity > 500
    ) {
        inventoryMessage.textContent =
            "Please check the collection point, item type and quantity.";
        inventoryMessage.style.color = "#b42318";
        return;
    }

    inventorySubmit.disabled = true;
    inventorySubmit.textContent = "Adding inventory...";

    inventoryMessage.textContent = "Recording received inventory...";
    inventoryMessage.style.color = "#285748";

    try {
        const response = await fetch(INVENTORY_URL, {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify(inventory)
        });

        const result = await response.json();

        if (!response.ok) {
            throw new Error(
                result.error || "Unable to receive inventory."
            );
        }

        inventoryMessage.textContent =
            `Successfully received ${inventory.quantity} ${inventory.item_type}${inventory.quantity === 1 ? "" : "s"}!`;
        inventoryMessage.style.color = "#285748";

        // Reset the quantity without losing the selected collection point.
        document.getElementById("inventory-quantity").value = "1";

        // Retrieve the updated inventory.
        await loadCollectionPoints();

    } catch (error) {
        console.error("Inventory submission failed:", error);

        inventoryMessage.textContent =
            error.message || "Something went wrong. Please try again.";

        inventoryMessage.style.color = "#b42318";

    } finally {
        inventorySubmit.disabled = false;
        inventorySubmit.textContent = "Add to inventory";
    }
});




// Register a new donation.
form.addEventListener("submit", async (event) => {
    event.preventDefault();

    const formData = new FormData(form);

    const donation = {
        item_type: String(formData.get("item_type") || "").trim(),
        quantity: Number(formData.get("quantity")),
        location: String(formData.get("location") || "").trim(),
        condition: String(formData.get("condition") || "").trim(),
        notes: String(formData.get("notes") || "").trim()
    };

    if (
        !["blanket", "jacket"].includes(donation.item_type) ||
        !Number.isInteger(donation.quantity) ||
        donation.quantity < 1 ||
        donation.quantity > 500 ||
        !donation.location
    ) {
        showMessage("Please check your donation details.", "error");
        return;
    }

    submitButton.disabled = true;
    submitButton.textContent = "Registering...";
    showMessage("Submitting your donation...");

    try {
        const response = await fetch(DONATIONS_URL, {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify(donation)
        });

        const result = await response.json();

        if (!response.ok) {
            throw new Error(result.error || "Unable to register donation.");
        }

        form.reset();

        showMessage("Thank you! Your donation was registered successfully.");

        await loadDonations();

    } catch (error) {
        console.error("Donation submission failed:", error);

        showMessage(
            error.message || "Something went wrong. Please try again.",
            "error"
        );

    } finally {
        submitButton.disabled = false;
        submitButton.textContent = "Register my donation";
    }
});


// Refresh donation list manually.
refreshButton.addEventListener("click", loadDonations);

// Filter donations when the selected option changes.
donationFilter.addEventListener("change", loadDonations);


// Load donations when the website opens.
loadDonations();

// Refresh collection points manually.
refreshCollectionPointsButton.addEventListener("click", loadCollectionPoints);

// Load collection points when the website opens.
loadCollectionPoints();
