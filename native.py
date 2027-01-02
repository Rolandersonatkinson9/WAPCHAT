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
        if (d == null) return;
        String type = d.optString("type");
        Context c = event.getContext();
        if (type.equals("cancel")) {
            event.preventDefault();
            stop(c);
            return;
        }
        if (type.equals("message") && d.optString("from").length() > 0) {
            event.preventDefault();
            if (!MainActivity.visible) chat(c, d.optString("from"), d.optString("fromName", "WAPCHAT"), event.getNotification().getBody());
            return;
        }
        if (!type.equals("audio") && !type.equals("video")) return;
        event.preventDefault();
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
        if (Build.VERSION.SDK_INT >= 26) {
            NotificationChannel ch = new NotificationChannel(Tools.channel(c), "Incoming calls", NotificationManager.IMPORTANCE_HIGH);
            ch.setSound(Tools.sound(c),
                new AudioAttributes.Builder().setUsage(AudioAttributes.USAGE_NOTIFICATION_RINGTONE).build());
            ch.enableVibration(true);
            ch.setLockscreenVisibility(Notification.VISIBILITY_PUBLIC);
            nm.createNotificationChannel(ch);
        }
        Intent full = new Intent(c, CallActivity.class).putExtra("callId", callId).putExtra("name", name)
            .putExtra("type", type).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
        PendingIntent screen = open(c, 1, full);
        Notification n = new NotificationCompat.Builder(c, Tools.channel(c))
            .setSmallIcon(c.getApplicationInfo().icon)
            .setContentTitle(name)
            .setContentText("Incoming " + type + " call")
            .setCategory(NotificationCompat.CATEGORY_CALL)
            .setPriority(NotificationCompat.PRIORITY_MAX)
            .setVisibility(NotificationCompat.VISIBILITY_PUBLIC)
            .setSound(Tools.sound(c), AudioManager.STREAM_RING)
            .setOngoing(true)
            .setTimeoutAfter(120000)
            .setFullScreenIntent(screen, true)
            .setContentIntent(screen)
            .addAction(0, "Decline", PendingIntent.getBroadcast(c, 2, new Intent(c, Tools.class).putExtra("callId", callId),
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
            CallExtension.stop(this);
            if (action.startsWith("decline:")) Tools.decline(this, action.substring(8));
            else startActivity(MainActivity.action(this, action));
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
import android.view.WindowManager;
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
        getBridge().getWebView().addJavascriptInterface(new Tools.Bridge(getApplicationContext()), "WapchatNative");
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
        getSystemService(NotificationManager.class).cancelAll();
        getSharedPreferences("wapchat_msgs", MODE_PRIVATE).edit().clear().apply();
        String a = getIntent().getStringExtra("callAction");
        if (a == null) return;
        getIntent().removeExtra("callAction");
        if (Build.VERSION.SDK_INT >= 27) setShowWhenLocked(true);
        String js = "localStorage.setItem('" + (a.startsWith("chat:") ? "wapchat_native_chat" : "wapchat_native_call") + "'," + JSONObject.quote(a) + ")";
        getBridge().getWebView().postDelayed(() -> getBridge().getWebView().evaluateJavascript(js, null), 100);
        if (a.startsWith("decline")) new Handler(Looper.getMainLooper()).postDelayed(() -> moveTaskToBack(true), 6000);
    }

    @Override
    public void onPause() {
        visible = false;
        super.onPause();
    }
}
'''
files['Tools'] = r'''
import android.app.NotificationManager;
import android.content.*;
import android.media.RingtoneManager;
import android.net.Uri;
import android.os.*;
import android.provider.MediaStore;
import android.util.Base64;
import android.webkit.JavascriptInterface;
import androidx.core.app.NotificationCompat;
import java.io.*;
import java.net.*;
import org.json.JSONObject;

public class Tools extends BroadcastReceiver {
    static SharedPreferences prefs(Context c) { return c.getSharedPreferences("wapchat", Context.MODE_PRIVATE); }

    static void decline(Context c, String id) {
        c.sendBroadcast(new Intent(c, Tools.class).putExtra("callId", id));
    }

    @Override
    public void onReceive(Context c, Intent i) {
        String id = i.getStringExtra("callId");
        CallExtension.stop(c);
        PendingResult result = goAsync();
        new Thread(() -> {
            try { reject(c, id); }
            catch (Exception e) { failed(c, id); }
            finally { result.finish(); }
        }).start();
    }

    static String res(Context c, String name) {
        return c.getString(c.getResources().getIdentifier(name, "string", c.getPackageName()));
    }

    static String post(String url, String type, String body, String token) throws Exception {
        HttpURLConnection h = (HttpURLConnection) new URL(url).openConnection();
        h.setConnectTimeout(4000);
        h.setReadTimeout(4000);
        h.setRequestMethod("POST");
        h.setRequestProperty("Content-Type", type);
        if (token != null) {
            h.setRequestProperty("Authorization", "Bearer " + token);
            h.setRequestProperty("X-HTTP-Method-Override", "PATCH");
        }
        h.setDoOutput(true);
        try (OutputStream o = h.getOutputStream()) { o.write(body.getBytes("UTF-8")); }
        if (h.getResponseCode() != 200) throw new IOException("HTTP " + h.getResponseCode());
        ByteArrayOutputStream out = new ByteArrayOutputStream();
        try (InputStream in = h.getInputStream()) {
            byte[] b = new byte[4096];
            int n;
            while ((n = in.read(b)) > 0) out.write(b, 0, n);
        }
        return out.toString("UTF-8");
    }

    static void reject(Context c, String id) throws Exception {
        String refresh = prefs(c).getString("token", "");
        String login = post("https://securetoken.googleapis.com/v1/token?key=" + res(c, "google_api_key"),
            "application/x-www-form-urlencoded",
            "grant_type=refresh_token&refresh_token=" + URLEncoder.encode(refresh, "UTF-8"), null);
        post("https://firestore.googleapis.com/v1/projects/" + res(c, "project_id") + "/databases/(default)/documents/calls/"
            + Uri.encode(id) + "?updateMask.fieldPaths=status&currentDocument.exists=true",
            "application/json", "{\"fields\":{\"status\":{\"stringValue\":\"rejected\"}}}",
            new JSONObject(login).getString("id_token"));
    }

    static void failed(Context c, String id) {
        if (Build.VERSION.SDK_INT >= 26)
            c.getSystemService(NotificationManager.class).createNotificationChannel(
                new android.app.NotificationChannel("wapchat_msg", "Messages", NotificationManager.IMPORTANCE_HIGH));
        c.getSystemService(NotificationManager.class).notify(7002, new NotificationCompat.Builder(c, "wapchat_msg")
            .setSmallIcon(c.getApplicationInfo().icon)
            .setContentTitle("Could not decline")
            .setContentText("Tap to open WAPCHAT and decline")
            .setAutoCancel(true)
            .setContentIntent(CallExtension.open(c, 4, MainActivity.action(c, "decline:" + id)))
            .build());
    }

    static Uri sound(Context c) {
        String u = prefs(c).getString("ring", "");
        return u.isEmpty() ? RingtoneManager.getDefaultUri(RingtoneManager.TYPE_RINGTONE) : Uri.parse(u);
    }

    static String channel(Context c) { return "wapchat_ring" + prefs(c).getString("ringId", ""); }

    public static class Bridge {
        private final Context c;
        Bridge(Context c) { this.c = c; }

        @JavascriptInterface
        public void token(String t) { prefs(c).edit().putString("token", t).apply(); }

        @JavascriptInterface
        public void ringtone(String data, String mime) {
            if (Build.VERSION.SDK_INT < 29) return;
            try {
                String old = prefs(c).getString("ring", "");
                String uri = "";
                if (!data.isEmpty()) {
                    ContentValues v = new ContentValues();
                    v.put(MediaStore.MediaColumns.DISPLAY_NAME, "wapchat_ring_" + System.currentTimeMillis());
                    v.put(MediaStore.MediaColumns.MIME_TYPE, mime);
                    v.put(MediaStore.MediaColumns.RELATIVE_PATH, Environment.DIRECTORY_RINGTONES);
                    v.put(MediaStore.Audio.Media.IS_RINGTONE, 1);
                    Uri u = c.getContentResolver().insert(MediaStore.Audio.Media.EXTERNAL_CONTENT_URI, v);
                    try (OutputStream o = c.getContentResolver().openOutputStream(u)) { o.write(Base64.decode(data, Base64.DEFAULT)); }
                    uri = u.toString();
                }
                c.getSystemService(NotificationManager.class).deleteNotificationChannel(channel(c));
                prefs(c).edit().putString("ring", uri).putString("ringId", "_" + System.currentTimeMillis()).apply();
                if (!old.isEmpty()) c.getContentResolver().delete(Uri.parse(old), null, null);
            } catch (Exception e) {
                android.util.Log.w("WAPCHAT", "ringtone", e);
            }
        }
    }
}
'''
for name, code in files.items():
    (src / (name + '.java')).write_text('package com.wapchat.app;\n' + code)

m = app / 'src/main/AndroidManifest.xml'
t = m.read_text()
if 'CallActivity' not in t:
    extra = '''<activity android:name="com.wapchat.app.CallActivity" android:exported="false" android:excludeFromRecents="true" android:launchMode="singleInstance" android:theme="@android:style/Theme.Black.NoTitleBar.Fullscreen" />
        <receiver android:name="com.wapchat.app.Tools" android:exported="false" />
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
