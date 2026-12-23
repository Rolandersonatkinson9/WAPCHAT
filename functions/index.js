const {onDocumentCreated} = require("firebase-functions/v2/firestore");
const admin = require("firebase-admin");
admin.initializeApp();

exports.sendCallNotification = onDocumentCreated("calls/{callId}", async (event) => {
  try {
    const call = event.data.data();
    if (!call) return;

    // FIX: App mo nagsesend ng "calling", hindi "ringing". Tanggapin pareho.
    if (call.status !== "calling" && call.status !== "ringing") return;

    // FIX: fromName - NEVER email. Kung email, "Someone"
    let fromName = (call.fromName || "").trim();
    if (!fromName || fromName.includes("@")) fromName = "Someone";

    // FIX: App nagsesend ng to = email lang. Yun ang gamitin pang-lookup, hindi toName.
    const toEmail = (call.to || "").toLowerCase().trim();
    const toName = (call.toName || "").trim();
    if (!toEmail && !toName) {
      console.log("WALANG toEmail at toName");
      return;
    }

    console.log("HINAHANAP:", toEmail || toName);
    let token = null;

    // STEP 1 - PINAKA-TAMA: doc ID ay email (ganito ka mag-save sa app)
    if (toEmail) {
      const byEmail = await admin.firestore().doc(`users/${toEmail}`).get();
      if (byEmail.exists) token = byEmail.data()?.fcmToken;
    }

    // STEP 2 - Fallback: hanapin by username kung may toName
    if (!token && toName) {
      const q = await admin.firestore().collection("users").where("username", "==", toName).limit(1).get();
      if (!q.empty) token = q.docs[0].data()?.fcmToken;
    }

    // STEP 3 - Fallback: doc ID ay username
    if (!token && toName) {
      const byDoc = await admin.firestore().doc(`users/${toName}`).get();
      if (byDoc.exists) token = byDoc.data()?.fcmToken;
    }

    if (!token) {
      console.log("WALANG TOKEN PARA KAY:", toEmail || toName);
      return;
    }

    console.log("MAGPAPADALA NA KAY:", toEmail || toName);

    await admin.messaging().send({
      token: token,
      notification: {
        title: "WAPCHAT - May Tumatawag!",
        body: `${fromName} is calling you!`
      },
      data: {
        type: "call",
        callId: event.params.callId,
        from: String(call.from || ""),
        fromName: String(fromName),
        to: String(toEmail || ""),
        callType: String(call.type || "audio"),
        video: String(call.type !== "audio")
      },
      android: { priority: "high" },
      apns: { payload: { aps: { sound: "default", contentAvailable: true } } }
    });

    console.log("NASEND NA KAY:", toEmail || toName);
  } catch (e) {
    console.log("ERROR:", e);
  }
});
