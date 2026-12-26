const functions = require('firebase-functions/v1');
const admin = require('firebase-admin');
admin.initializeApp();

exports.sendCallNotification = functions.firestore
  .document('calls/{callId}')
  .onCreate(async (snap, context) => {
    try {
      const call = snap.data();
      if (!call) return null;
      if (call.status !== "calling" && call.status !== "ringing") return null;

      let fromName = (call.fromName || "").trim();
      if (!fromName || fromName.includes("@")) fromName = "Someone";

      const toEmail = (call.to || "").toLowerCase().trim();
      const toName = (call.toName || "").trim();

      if (!toEmail && !toName) {
        console.log("WALANG toEmail at toName");
        return null;
      }

      let token = null;

      // STEP 1 - doc ID ay email
      if (toEmail) {
        const byEmail = await admin.firestore().doc(`users/${toEmail}`).get();
        if (byEmail.exists) {
          token = byEmail.data()?.fcmToken;
        }
      }

      // STEP 2 - hanapin by email field
      if (!token && toEmail) {
        const q = await admin.firestore().collection("users").where("email", "==", toEmail).limit(1).get();
        if (!q.empty) {
          token = q.docs[0].data()?.fcmToken;
        }
      }

      // STEP 3 - hanapin by username
      if (!token && toName) {
        const q2 = await admin.firestore().collection("users").where("username", "==", toName).limit(1).get();
        if (!q2.empty) {
          token = q2.docs[0].data()?.fcmToken;
        }
        if (!token) {
          const q3 = await admin.firestore().collection("users").where("usernameLower", "==", toName.toLowerCase()).limit(1).get();
          if (!q3.empty) {
            token = q3.docs[0].data()?.fcmToken;
          }
        }
      }

      if (!token) {
        console.log("WALANG TOKEN PARA KAY:", toEmail || toName);
        return null;
      }

      const callId = context.params.callId;
      const callType = String(call.type || "audio");

      await admin.messaging().send({
        token: token,
        notification: {
          title: "WAPCHAT - May Tumatawag!",
          body: `${fromName} is calling you!`
        },
        data: {
          type: "call",
          callId: String(callId),
          from: String(call.from || ""),
          fromName: String(fromName),
          to: String(toEmail || ""),
          callType: callType,
          call_type: callType,
          video: String(callType !== "audio")
        },
        android: {
          priority: "high",
          ttl: 45000
        },
        apns: {
          headers: { "apns-priority": "10" },
          payload: {
            aps: {
              sound: "default",
              contentAvailable: true,
              alert: {
                title: "WAPCHAT - May Tumatawag!",
                body: `${fromName} is calling you!`
              }
            }
          }
        }
      });

      console.log("NASEND NA KAY:", toEmail || toName);
      return null;
    } catch (e) {
      console.log("ERROR:", e);
      return null;
    }
  });
