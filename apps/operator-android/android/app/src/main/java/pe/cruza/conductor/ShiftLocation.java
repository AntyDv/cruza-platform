package pe.cruza.conductor;

import android.app.*;
import android.content.*;
import android.location.*;
import android.os.*;
import android.content.pm.PackageManager;
import android.Manifest;
import java.util.UUID;
import com.getcapacitor.JSObject;

public class ShiftLocation extends Service implements LocationListener {
    private LocationManager manager;
    private final Handler handler = new Handler(Looper.getMainLooper());
    private long until;
    private String shift;
    private String driver;
    static volatile boolean visible = true;

    @Override public IBinder onBind(Intent intent) { return null; }

    @Override public int onStartCommand(Intent intent, int flags, int startId) {
        until = intent.getLongExtra("until", 0);
        shift = intent.getStringExtra("shift");
        driver = intent.getStringExtra("driver");
        if (checkSelfPermission(Manifest.permission.ACCESS_FINE_LOCATION) != PackageManager.PERMISSION_GRANTED
                || until <= System.currentTimeMillis()) {
            stopSelf();
            return START_NOT_STICKY;
        }
        Notification.Builder builder;
        if (Build.VERSION.SDK_INT >= 26) {
            getSystemService(NotificationManager.class).createNotificationChannel(
                new NotificationChannel("field", "Jornada en curso", NotificationManager.IMPORTANCE_LOW));
            builder = new Notification.Builder(this, "field");
        } else builder = new Notification.Builder(this);
        PendingIntent open = PendingIntent.getActivity(this, 0, new Intent(this, MainActivity.class),
            PendingIntent.FLAG_IMMUTABLE | PendingIntent.FLAG_UPDATE_CURRENT);
        try {
            startForeground(42,builder.setOngoing(true).setSmallIcon(android.R.drawable.ic_menu_mylocation)
                .setContentTitle("CRUZA · Jornada activa").setContentIntent(open)
                .setContentText("Ubicación en uso. Abre CRUZA para pausar o finalizar.").build());
            manager=getSystemService(LocationManager.class);
            manager.requestLocationUpdates(LocationManager.GPS_PROVIDER,15000,0,this);
            handler.removeCallbacksAndMessages(null);
            handler.postDelayed(() -> stopSelf(startId),Math.max(1,until-System.currentTimeMillis()));
        } catch (RuntimeException e) {
            stopSelf();
        }
        return START_NOT_STICKY;
    }

    @Override public void onLocationChanged(Location loc) {
        if (!loc.hasAccuracy() || !LocationPolicy.accepts(visible, loc.getTime(),
                System.currentTimeMillis(), until, loc.getAccuracy())) return;
        JSObject fix = new JSObject();
        fix.put("driver",driver);
        fix.put("shift",shift);
        fix.put("event_id", UUID.randomUUID().toString());
        fix.put("timestamp", loc.getTime());
        fix.put("latitude", loc.getLatitude());
        fix.put("longitude", loc.getLongitude());
        fix.put("accuracy",loc.getAccuracy());
        FieldTracking.deliver(fix);
    }
    @Override public void onProviderDisabled(String name) {}
    @Override public void onProviderEnabled(String name) {}
    @Override public void onStatusChanged(String name,int status,Bundle extras) {}

    @Override public void onDestroy() {
        handler.removeCallbacksAndMessages(null);
        if(manager!=null)manager.removeUpdates(this);
        super.onDestroy();
    }
}
