package pe.cruza.conductor;

import android.content.Intent;
import android.os.Build;
import com.getcapacitor.*;
import com.getcapacitor.annotation.CapacitorPlugin;
import java.lang.ref.WeakReference;

@CapacitorPlugin(name="FieldTracking")
public class FieldTracking extends Plugin {
    private static volatile WeakReference<FieldTracking> current=new WeakReference<>(null);

    static void deliver(JSObject fix) {
        FieldTracking plugin=current.get();
        if(plugin!=null) plugin.notifyListeners("position",fix,true);
    }
    @Override protected void handleOnResume(){ ShiftLocation.visible=true; }
    @Override protected void handleOnPause(){ ShiftLocation.visible=false; }
    @Override protected void handleOnDestroy(){
        getContext().stopService(new Intent(getContext(),ShiftLocation.class));
    }
    @PluginMethod public void start(PluginCall call) {
        current=new WeakReference<>(this);
        Intent service=new Intent(getContext(),ShiftLocation.class)
            .putExtra("driver",call.getString("driver"))
            .putExtra("shift",call.getString("shift"))
            .putExtra("until",call.getLong("until",0L).longValue());
        try {
            if(Build.VERSION.SDK_INT>=26)getContext().startForegroundService(service);
            else getContext().startService(service);
            call.resolve();
        } catch(RuntimeException e) {
            call.reject("No se pudo iniciar el seguimiento en segundo plano.");
        }
    }
    @PluginMethod public void stop(PluginCall call) {
        getContext().stopService(new Intent(getContext(),ShiftLocation.class));
        call.resolve();
    }
}
