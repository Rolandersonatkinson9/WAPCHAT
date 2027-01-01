import pathlib
app = pathlib.Path(__file__).resolve().parent / 'android/app'
src = app / 'src/main/java/com/wapchat/app'
src.mkdir(parents=True, exist_ok=True)
files = {}
files['CallExtension'] = '''
import android.app.*;
import android.content.*;
import android.media.*;
import android.os.Build;
import androidx.core.app.NotificationCompat;
import androidx.core.app.Person;
import androidx.core.graphics.drawable.IconCompat;
import android.graphics.*;
import com.onesignal.notifications.INotificationReceivedEvent;
import com.onesignal.notifications.INotificationServiceExtension;
import org.json.JSONObject;

public class CallExtension implements INotificationServiceExtension {
    static final int ID = 7001;

    @Override
    public void onNotificationReceived(INotificationReceivedEvent event) {
        JSONObject d = event.getNotification().getAdditionalData();
        if (d == null) { event.preventDefault(); return; }
        String type = d.optString("type", "").toLowerCase();
        Context c = event.getContext();
        if (type.equals("cancel")) {
            event.preventDefault();
            stop(c);
            return;
        }
        if (type.equals("call")) {
            String callType = d.optString("callType", d.optString("call_type", "")).toLowerCase();
            if (!callType.equals("audio") && !callType.equals("video")) {
                event.preventDefault();
                return;
            }
            type = callType;
        }
        if (type.equals("message") || type.equals("chat")) {
            event.preventDefault();
            if (!MainActivity.visible && d.optString("from").length() > 0)
                chat(c, d.optString("from"), d.optString("fromName", "WAPCHAT"), event.getNotification().getBody());
            return;
        }
        if (!type.equals("audio") && !type.equals("video")) {
            event.preventDefault();
            return;
        }
        event.preventDefault();
        if (d.optString("callId").isEmpty()) return;
        if (!MainActivity.visible) ring(c, d.optString("callId"), d.optString("fromName", "WAPCHAT"), type);
    }

    static void chat(Context c, String from, String name, String text) {
        NotificationManager nm = c.getSystemService(NotificationManager.class);
        if (Build.VERSION.SDK_INT >= 26)
            nm.createNotificationChannel(new NotificationChannel("wapchat_msg", "Messages", NotificationManager.IMPORTANCE_HIGH));
        SharedPreferences p = c.getSharedPreferences("wapchat_msgs", Context.MODE_PRIVATE);
        NotificationCompat.MessagingStyle style = new NotificationCompat.MessagingStyle(new Person.Builder().setName("You").build());
        Bitmap face = Bitmap.createBitmap(128, 128, Bitmap.Config.ARGB_8888);
        Canvas canvas = new Canvas(face);
        Paint paint = new Paint(Paint.ANTI_ALIAS_FLAG);
        paint.setColor(0xFF7C3AED);
        canvas.drawCircle(64, 64, 64, paint);
        paint.setColor(0xFFFFFFFF);
        paint.setTextSize(64);
        paint.setTextAlign(Paint.Align.CENTER);
        canvas.drawText(name.length() > 0 ? name.substring(0, 1).toUpperCase() : "W", 64, 86, paint);
        Person sender = new Person.Builder().setName(name).setIcon(IconCompat.createWithBitmap(face)).build();
        org.json.JSONArray list;
        try { list = new org.json.JSONArray(p.getString(from, "[]")); } catch (Exception e) { list = new org.json.JSONArray(); }
        list.put(new JSONObject(java.util.Collections.singletonMap("m", System.currentTimeMillis() + "|" + text)));
        while (list.length() > 8) list.remove(0);
        p.edit().putString(from, list.toString()).apply();
        for (int i = 0; i < list.length(); i++) {
            String[] m = list.optJSONObject(i).optString("m").split("[|]", 2);
            style.addMessage(m[1], Long.parseLong(m[0]), sender);
        }
        nm.notify(from.hashCode(), new NotificationCompat.Builder(c, "wapchat_msg")
            .setSmallIcon(c.getApplicationInfo().icon)
            .setStyle(style)
            .setLargeIcon(face)
            .setCategory(NotificationCompat.CATEGORY_MESSAGE)
            .setPriority(NotificationCompat.PRIORITY_HIGH)
            .setDefaults(Notification.DEFAULT_ALL)
            .setAutoCancel(true)
            .setContentIntent(open(c, from.hashCode(), MainActivity.action(c, "chat:" + from)))
            .build());
    }

    static void stop(Context c) {
        c.getSystemService(NotificationManager.class).cancel(ID);
        if (CallActivity.current != null) CallActivity.current.finish();
    }

    static PendingIntent open(Context c, int code, Intent i) {
        return PendingIntent.getActivity(c, code, i, PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE);
    }

    static void ring(Context c, String callId, String name, String type) {
        try {
            if (System.currentTimeMillis() - Long.parseLong(callId.substring(callId.lastIndexOf('_') + 1)) > 300000) return;
        } catch (NumberFormatException e) { }
        NotificationManager nm = c.getSystemService(NotificationManager.class);
        String savedSound = c.getSharedPreferences("wapchat", Context.MODE_PRIVATE)
            .getString("callRingtoneUri", "");
        android.net.Uri soundUri = savedSound.isEmpty()
            ? RingtoneManager.getDefaultUri(RingtoneManager.TYPE_RINGTONE)
            : android.net.Uri.parse(savedSound);
        String channelId = "wapchat_ring_" + Integer.toHexString(soundUri.toString().hashCode());
        if (Build.VERSION.SDK_INT >= 26) {
            NotificationChannel ch = new NotificationChannel(channelId, "Incoming calls", NotificationManager.IMPORTANCE_HIGH);
            ch.setSound(soundUri,
                new AudioAttributes.Builder().setUsage(AudioAttributes.USAGE_NOTIFICATION_RINGTONE).build());
            ch.enableVibration(true);
            ch.setLockscreenVisibility(Notification.VISIBILITY_PUBLIC);
            nm.createNotificationChannel(ch);
        }
        Intent full = new Intent(c, CallActivity.class).putExtra("callId", callId).putExtra("name", name)
            .putExtra("type", type).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
        PendingIntent screen = open(c, 1, full);
        Notification n = new NotificationCompat.Builder(c, channelId)
            .setSmallIcon(c.getApplicationInfo().icon)
            .setContentTitle(name)
            .setContentText("Incoming " + type + " call")
            .setCategory(NotificationCompat.CATEGORY_CALL)
            .setPriority(NotificationCompat.PRIORITY_MAX)
            .setVisibility(NotificationCompat.VISIBILITY_PUBLIC)
            .setOngoing(true)
            .setOnlyAlertOnce(true)
            .setTimeoutAfter(120000)
            .setFullScreenIntent(screen, true)
            .setContentIntent(screen)
            .addAction(0, "Decline", PendingIntent.getBroadcast(c, 2,
                new Intent(c, CallActionReceiver.class).putExtra("callId", callId),
                PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE))
            .addAction(0, "Answer", open(c, 3, MainActivity.action(c, "answer:" + callId)))
            .build();
        n.flags |= Notification.FLAG_INSISTENT;
        nm.notify(ID, n);
    }
}
'''
files['CallActivity'] = '''
import android.app.Activity;
import android.os.*;
import android.view.*;
import android.widget.*;

public class CallActivity extends Activity {
    static CallActivity current;
    private final Handler handler = new Handler(Looper.getMainLooper());

    @Override
    protected void onCreate(Bundle state) {
        super.onCreate(state);
        current = this;
        if (Build.VERSION.SDK_INT >= 27) {
            setShowWhenLocked(true);
            setTurnScreenOn(true);
        }
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_SHOW_WHEN_LOCKED
            | WindowManager.LayoutParams.FLAG_TURN_SCREEN_ON | WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        String id = getIntent().getStringExtra("callId");
        LinearLayout box = new LinearLayout(this);
        box.setOrientation(LinearLayout.VERTICAL);
        box.setGravity(Gravity.CENTER);
        box.setPadding(60, 60, 60, 60);
        box.setBackgroundColor(0xFF1A0033);
        TextView t = new TextView(this);
        t.setText(getIntent().getStringExtra("name") + "\\nIncoming " + getIntent().getStringExtra("type") + " call");
        t.setTextSize(28);
        t.setTextColor(0xFFFFFFFF);
        t.setGravity(Gravity.CENTER);
        t.setPadding(0, 0, 0, 200);
        box.addView(t);
        button(box, "Answer", 0xFF22C55E, "answer:" + id);
        button(box, "Decline", 0xFFFF2D55, "decline:" + id);
        setContentView(box);
        handler.postDelayed(this::finish, 120000);
    }

    private void button(LinearLayout box, String label, int color, String action) {
        Button b = new Button(this);
        b.setText(label);
        b.setTextSize(22);
        b.setTextColor(0xFFFFFFFF);
        b.setBackgroundColor(color);
        LinearLayout.LayoutParams p = new LinearLayout.LayoutParams(-1, 180);
        p.setMargins(0, 30, 0, 30);
        box.addView(b, p);
        b.setOnClickListener(v -> {
            if (action.startsWith("decline:")) {
                String callId = action.substring("decline:".length());
                sendBroadcast(new android.content.Intent(this, CallActionReceiver.class).putExtra("callId", callId));
                finish();
                return;
            }
            CallExtension.stop(this);
            startActivity(MainActivity.action(this, action));
        });
    }

    @Override
    protected void onDestroy() {
        handler.removeCallbacksAndMessages(null);
        if (current == this) current = null;
        super.onDestroy();
    }
}
'''
files['MainActivity'] = '''
import android.app.NotificationManager;
import android.content.*;
import android.net.Uri;
import android.os.*;
import android.provider.Settings;
import android.webkit.JavascriptInterface;
import android.provider.MediaStore;
import android.content.ContentValues;
import android.util.Base64;
import java.io.OutputStream;
import com.getcapacitor.BridgeActivity;
import org.json.JSONObject;

public class MainActivity extends BridgeActivity {
    static boolean visible;

    static Intent action(Context c, String a) {
        return new Intent(c, MainActivity.class).putExtra("callAction", a)
            .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_SINGLE_TOP | Intent.FLAG_ACTIVITY_CLEAR_TOP);
    }

    @Override
    public void onCreate(Bundle state) {
        super.onCreate(state);
        getBridge().getWebView().addJavascriptInterface(new WapchatBridge(this), "WapchatNative");
        if (Build.VERSION.SDK_INT >= 34 && !getSystemService(NotificationManager.class).canUseFullScreenIntent()) {
            SharedPreferences p = getSharedPreferences("wapchat", MODE_PRIVATE);
            if (!p.getBoolean("asked", false)) {
                p.edit().putBoolean("asked", true).apply();
                startActivity(new Intent(Settings.ACTION_MANAGE_APP_USE_FULL_SCREEN_INTENT, Uri.parse("package:" + getPackageName())));
            }
        }
    }

    @Override
    protected void onNewIntent(Intent i) {
        super.onNewIntent(i);
        setIntent(i);
    }

    @Override
    public void onResume() {
        super.onResume();
        visible = true;
        CallExtension.stop(this);
        getSharedPreferences("wapchat_msgs", MODE_PRIVATE).edit().clear().apply();
        String a = getIntent().getStringExtra("callAction");
        if (a == null) return;
        getIntent().removeExtra("callAction");
        if (Build.VERSION.SDK_INT >= 27) setShowWhenLocked(true);
        String js = "localStorage.setItem('" + (a.startsWith("chat:") ? "wapchat_native_chat" : "wapchat_native_call") + "'," + JSONObject.quote(a) + ")";
        getBridge().getWebView().postDelayed(() -> getBridge().getWebView().evaluateJavascript(js, null), 100);
        if (a.startsWith("decline")) new Handler(Looper.getMainLooper()).postDelayed(() -> moveTaskToBack(true), 6000);
    }

    public static class WapchatBridge {
        private final Context context;
        WapchatBridge(Context c) { context = c.getApplicationContext(); }

        @JavascriptInterface
        public void setFirebaseToken(String token) {
            if (token != null && !token.isEmpty())
                context.getSharedPreferences("wapchat", Context.MODE_PRIVATE).edit()
                    .putString("firebaseIdToken", token).apply();
        }

        @JavascriptInterface
        public void setCallRingtone(String base64, String mime, String name) {
            try {
                byte[] bytes = Base64.decode(base64, Base64.DEFAULT);
                if (bytes.length == 0 || bytes.length > 20 * 1024 * 1024) return;
                ContentValues values = new ContentValues();
                values.put(MediaStore.Audio.Media.DISPLAY_NAME, "WAPCHAT ring");
                values.put(MediaStore.Audio.Media.MIME_TYPE,
                    (mime == null || mime.isEmpty()) ? "audio/mpeg" : mime);
                if (Build.VERSION.SDK_INT >= 29)
                    values.put(MediaStore.Audio.Media.RELATIVE_PATH, Environment.DIRECTORY_RINGTONES + "/WAPCHAT");
                values.put(MediaStore.Audio.Media.IS_RINGTONE, 1);
                Uri uri = context.getContentResolver().insert(MediaStore.Audio.Media.EXTERNAL_CONTENT_URI, values);
                if (uri == null) return;
                try (OutputStream out = context.getContentResolver().openOutputStream(uri)) {
                    if (out == null) throw new IllegalStateException("Cannot open ringtone file");
                    out.write(bytes);
                    out.flush();
                }
                SharedPreferences prefs = context.getSharedPreferences("wapchat", Context.MODE_PRIVATE);
                String previous = prefs.getString("callRingtoneUri", "");
                prefs.edit().putString("callRingtoneUri", uri.toString()).apply();
                if (previous != null && !previous.isEmpty() && !previous.equals(uri.toString())) {
                    try { context.getContentResolver().delete(Uri.parse(previous), null, null); } catch (Exception ignored) { }
                }
            } catch (Exception ignored) { }
        }
    }

    @Override
    public void onPause() {
        visible = false;
        super.onPause();
    }
}
'''
files['CallActionReceiver'] = '''
import android.content.*;
import android.net.Uri;
import android.app.*;
import android.os.*;
import java.net.*;
import java.io.*;
import org.json.JSONObject;

public class CallActionReceiver extends BroadcastReceiver {
    private static final String PROJECT = "wapchat-f6126";

    @Override
    public void onReceive(Context context, Intent intent) {
        String callId = intent.getStringExtra("callId");
        if (callId == null || callId.isEmpty()) return;
        CallExtension.stop(context);
        PendingResult pending = goAsync();
        new Thread(() -> {
            HttpURLConnection connection = null;
            try {
                String token = context.getSharedPreferences("wapchat", Context.MODE_PRIVATE)
                    .getString("firebaseIdToken", "");
                if (token.isEmpty()) return;
                String url = "https://firestore.googleapis.com/v1/projects/" + PROJECT
                    + "/databases/(default)/documents/calls/" + Uri.encode(callId)
                    + "?updateMask.fieldPaths=status";
                connection = (HttpURLConnection) new URL(url).openConnection();
                connection.setRequestMethod("PATCH");
                connection.setConnectTimeout(10000);
                connection.setReadTimeout(10000);
                connection.setDoOutput(true);
                connection.setRequestProperty("Authorization", "Bearer " + token);
                connection.setRequestProperty("Content-Type", "application/json");
                byte[] body = ("{" + (char)34 + "fields" + (char)34 + ":" + "{" + (char)34 + "status" + (char)34 + ":" + "{" + (char)34 + "stringValue" + (char)34 + ":" + (char)34 + "rejected" + (char)34 + "}" + "}" + "}").getBytes("UTF-8");
                try (OutputStream out = connection.getOutputStream()) { out.write(body); }
                connection.getResponseCode();
            } catch (Exception ignored) {
            } finally {
                if (connection != null) connection.disconnect();
                pending.finish();
            }
        }, "WAPCHAT-Decline").start();
    }
}
'''
for name, code in files.items():
    (src / (name + '.java')).write_text('package com.wapchat.app;\n' + code)

m = app / 'src/main/AndroidManifest.xml'
t = m.read_text()
if 'CallActivity' not in t:
    extra = '''<activity android:name="com.wapchat.app.CallActivity" android:exported="false" android:excludeFromRecents="true" android:launchMode="singleInstance" android:theme="@android:style/Theme.Black.NoTitleBar.Fullscreen" />
        <receiver android:name="com.wapchat.app.CallActionReceiver" android:exported="false" />
        <meta-data android:name="com.onesignal.NotificationServiceExtension" android:value="com.wapchat.app.CallExtension" />
    </application>'''
    m.write_text(t.replace('</application>', extra))

g = app / 'build.gradle'
t = g.read_text()
if 'com.onesignal:OneSignal' not in t:
    g.write_text(t + "\ndependencies {\n    implementation 'com.onesignal:OneSignal:5.11.0'\n}\n")
print('native call files added')

# Google Play: target Android 16 (API 36)
import json, re
root = app.parent
v = root / 'variables.gradle'
if v.exists():
    v.write_text(re.sub(r'(compileSdkVersion|targetSdkVersion)\s*=\s*\d+', r'\1 = 36', v.read_text()))
    props = root / 'gradle.properties'
    props.write_text(props.read_text() + '\nandroid.suppressUnsupportedCompileSdk=36\n')
cfg = app / 'src/main/assets/capacitor.config.json'
if cfg.exists():
    data = json.loads(cfg.read_text())
    data.setdefault('android', {})['adjustMarginsForEdgeToEdge'] = 'force'
    cfg.write_text(json.dumps(data))
print('target API 36')
