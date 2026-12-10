const {onDocumentCreated} = require("firebase-functions/v2/firestore");
const admin = require("firebase-admin");
admin.initializeApp();

exports.sendCallNotification = onDocumentCreated("calls/{callId}", async (event) => {
  try {
    const call = event.data.data();
    if (!call || call.status !== "ringing") return;

    const toName = call.toName || call.toUsername || call.receiverName || "";
    const fromName = call.fromName || call.from || "Someone";
    if (!toName) {
      console.log("WALANG toName, hindi makapadala");
      return;
    }

    console.log("HINAHANAP SI USERNAME:", toName);

    // STEP 1: Hanapin sa users kung saan username == toName
    // Ito yung tama sayo kasi private yung email, username lang pwede i-search
    let token = null;
    const q = await admin.firestore().collection("users").where("username", "==", toName).limit(1).get();
    if (!q.empty) token = q.docs[0].data()?.fcmToken;

    // STEP 2: Kung wala pa rin, baka yung doc ID mismo ay username
    if (!token) {
      const byDoc = await admin.firestore().doc(`users/${toName}`).get();
      if (byDoc.exists) token = byDoc.data()?.fcmToken;
    }

    // STEP 3: Kung wala pa rin, baka lowercase yung username
    if (!token) {
      const q2 = await admin.firestore().collection("users").where("username", "==", String(toName).toLowerCase()).limit(1).get();
      if (!q2.empty) token = q2.docs[0].data()?.fcmToken;
    }

    if (!token) {
      console.log("WALANG TOKEN PARA KAY USERNAME:", toName);
      return;
    }

    console.log("MAGPAPADALA NA KAY USERNAME:", toName);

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
      android: { priority: "high" }
    });
    console.log("NASEND NA KAY:", toName);
  } catch (e) {
    console.log("ERROR:", e);
  }
});
