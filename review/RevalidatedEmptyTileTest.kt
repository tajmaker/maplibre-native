package org.maplibre.android.maps

import android.util.Log
import androidx.test.core.app.ActivityScenario
import androidx.test.ext.junit.runners.AndroidJUnit4
import okhttp3.OkHttpClient
import okhttp3.Protocol
import okhttp3.Response
import okhttp3.ResponseBody.Companion.toResponseBody
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith
import org.maplibre.android.camera.CameraPosition
import org.maplibre.android.geometry.LatLng
import org.maplibre.android.module.http.HttpRequestUtil
import org.maplibre.android.testapp.activity.espresso.EspressoTestActivity
import java.util.UUID
import java.util.concurrent.CountDownLatch
import java.util.concurrent.TimeUnit
import java.util.concurrent.atomic.AtomicInteger

@RunWith(AndroidJUnit4::class)
class RevalidatedEmptyTileTest {
    @Test
    fun idleAfterConditionalNotModifiedOnExpiredEmptyVectorTile() {
        val initialResponses = AtomicInteger()
        val conditionalResponses = AtomicInteger()
        val path = "/${UUID.randomUUID()}/"
        val client = OkHttpClient.Builder().addInterceptor { chain ->
            val request = chain.request()
            // This diagnostic never calls chain.proceed: all traffic is local.
            val code = if (request.url.host != "empty-tile.invalid" || !request.url.encodedPath.startsWith(path)) {
                404
            } else if (request.header("If-Modified-Since") != null) {
                conditionalResponses.incrementAndGet()
                304
            } else {
                initialResponses.incrementAndGet()
                204
            }
            Response.Builder().request(request).protocol(Protocol.HTTP_1_1).code(code).message("")
                .header("Cache-Control", "must-revalidate, public, max-age=10")
                .header("Last-Modified", "Mon, 01 Dec 2025 00:00:00 GMT")
                .body(ByteArray(0).toResponseBody()).build()
        }.build()
        HttpRequestUtil.setOkHttpClient(client)
        try {
            ActivityScenario.launch(EspressoTestActivity::class.java).use { scenario ->
                val ready = CountDownLatch(1)
                lateinit var map: MapLibreMap
                scenario.onActivity { activity ->
                    activity.mapView.getMapAsync {
                        map = it
                        map.cameraPosition = CameraPosition.Builder()
                            .target(LatLng(46.23, 7.36)).zoom(13.0).build()
                        ready.countDown()
                    }
                }
                assertTrue("Map never initialized", ready.await(25, TimeUnit.SECONDS))
                fun loadStyle(json: String, timeoutSeconds: Long): Boolean {
                    val idle = CountDownLatch(1)
                    lateinit var listener: MapView.OnDidBecomeIdleListener
                    scenario.onActivity { activity ->
                        var loaded = false
                        listener = MapView.OnDidBecomeIdleListener {
                            if (loaded) idle.countDown()
                        }
                        activity.mapView.addOnDidBecomeIdleListener(listener)
                        map.setStyle(Style.Builder().fromJson(json)) { loaded = true }
                    }
                    val becameIdle = idle.await(timeoutSeconds, TimeUnit.SECONDS)
                    scenario.onActivity { it.mapView.removeOnDidBecomeIdleListener(listener) }
                    return becameIdle
                }

                fun style(withTiles: Boolean): String {
                    val source = if (withTiles) {
                        """"empty":{"type":"vector","tiles":["https://empty-tile.invalid${path}{z}/{x}/{y}.pbf"]}"""
                    } else ""
                    val line = if (withTiles) {
                        """,{"id":"lines","type":"line","source":"empty","source-layer":"lines"}"""
                    } else ""
                    return """{"version":8,"sources":{$source},"layers":[{"id":"bg","type":"background"}$line]}"""
                }

                assertTrue("Initial style never became idle", loadStyle(style(true), 25))
                assertTrue("No initial HTTP 204 received", initialResponses.get() > 0)
                Thread.sleep(12_000)
                assertTrue("Style without vector source never became idle", loadStyle(style(false), 15))
                val before = conditionalResponses.get()
                val idleAfterReadd = loadStyle(style(true), 20)
                val revalidated = conditionalResponses.get() - before
                Log.i("EmptyTile5203", "initial204=${initialResponses.get()} afterReadd304=$revalidated idleAfterReadd=$idleAfterReadd")
                assertTrue("Did not exercise a cache revalidation after source re-add", revalidated > 0)
                assertTrue("MAPLIBRE_5203: No idle after revalidated empty vector tile", idleAfterReadd)
            }
        } finally {
            HttpRequestUtil.setOkHttpClient(null)
        }
    }
}
