
// Blanket Run — Frontend application

// Find the Codespaces API URL automatically.
// The frontend will run on port 8080 and the API on port 3000.
const API_BASE_URL = (() => {
    const hostname = window.location.hostname;
    const match = hostname.match(/^(.*)-\d+\.app\.github\.dev$/);

    if (match) {
        return `${window.location.protocol}//${match[1]}-3000.app.github.dev`;
    }

    // Local development fallback.
    return "http://127.0.0.1:3000";
})();

const DONATIONS_URL = `${API_BASE_URL}/donations`;

const form = document.getElementById("donation-form");
const submitButton = document.getElementById("submit-button");
const formMessage = document.getElementById("form-message");
const donationList = document.getElementById("donation-list");
const donationCount = document.getElementById("donation-count");
const refreshButton = document.getElementById("refresh-button");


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
    location.textContent = `Location: ${donation.location || "Not provided"}`;

    const status = document.createElement("p");
    status.textContent =
        `Status: ${donation.status || "Available"}`;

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

    return card;
}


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

        donations.forEach(donation => {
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


// Load donations when the website opens.
loadDonations();
