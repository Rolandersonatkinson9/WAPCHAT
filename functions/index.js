const {onDocumentCreated} = require("firebase-functions/v2/firestore");
const admin = require("firebase-admin");
admin.initializeApp();

exports.sendCallNotification = onDocumentCreated("calls/{callId}", async (event) => {
  try {
    const call = event.data.data();
    if (!call || call.status !== "ringing") return;

    const toName = (call.toName || call.toUsername || call.receiverName || "").trim();
    // FIX 1: NEVER use email for fromName. Kung email ang laman, gawing "Someone"
    let fromName = (call.fromName || "").trim();
    if (!fromName || fromName.includes("@")) fromName = "Someone";

    // FIX 2: Kung walang toName, gamitin ang call.to (email) pang-server lookup lang - hindi ito ipapakita sa user
    const toEmail = (call.to || "").toLowerCase().trim();

    if (!toName && !toEmail) {
      console.log("WALANG toName at toEmail, hindi makapadala");
      return;
    }

    console.log("HINAHANAP SI USERNAME:", toName || toEmail);

    let token = null;

    // STEP 1: Hanapin sa users kung saan username == toName
    if (toName) {
      const q = await admin.firestore().collection("users").where("username", "==", toName).limit(1).get();
      if (!q.empty) token = q.docs[0].data()?.fcmToken;
    }

    // STEP 2: Kung wala pa rin, baka yung doc ID mismo ay username
    if (!token && toName) {
      const byDoc = await admin.firestore().doc(`users/${toName}`).get();
      if (byDoc.exists) token = byDoc.data()?.fcmToken;
    }

    // STEP 3: Kung wala pa rin, baka lowercase yung username
    if (!token && toName) {
      const q2 = await admin.firestore().collection("users").where("username", "==", String(toName).toLowerCase()).limit(1).get();
      if (!q2.empty) token = q2.docs[0].data()?.fcmToken;
    }

    // STEP 4: Fallback - doc ID ay email (server-side lang, hindi ipapakita sa user)
    if (!token && toEmail) {
      const byEmail = await admin.firestore().doc(`users/${toEmail}`).get();
      if (byEmail.exists) token = byEmail.data()?.fcmToken;
    }

    if (!token) {
      console.log("WALANG TOKEN PARA KAY USERNAME:", toName || toEmail);
      return;
    }

    console.log("MAGPAPADALA NA KAY USERNAME:", toName || toEmail);

    await admin.messaging().send({
      token: token,
      notification: {
        title: "WAPCHAT - May Tumatawag!",
        body: `${fromName} is calling you!`
      },
      data: {
        type: "call",
        callId: event.params.callId,
        fromName: String(fromName),
        video: String(call.type !== "audio")
      },
      android: { priority: "high" },
      apns: { payload: { aps: { sound: "default", contentAvailable: true } } }
    });

    console.log("NASEND NA KAY:", toName || toEmail);
  } catch (e) {
    console.log("ERROR:", e);
  }
});