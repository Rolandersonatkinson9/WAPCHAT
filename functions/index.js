const {onDocumentCreated} = require("firebase-functions/v2/firestore");
const admin = require("firebase-admin");
admin.initializeApp();
exports.sendCallNotification = onDocumentCreated("calls/{callId}", async (event) => {
  const call = event.data.data();
  if (!call || call.status !== "ringing") return;
  const userSnap = await admin.firestore().doc(`users/${call.to}`).get();
  const token = userSnap.data()?.fcmToken;
  if (!token) return;
  await admin.messaging().send({
    token: token,
    notification: { title: "WAPCHAT - May Tumatawag!", body: `${call.fromName} is calling you!` },
    data: { type: "call", callId: event.params.callId, fromName: call.fromName, video: String(call.video) },
    android: { priority: "high" }
  });
});
