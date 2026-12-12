import type { CapacitorConfig } from '@capacitor/cli'

const config: CapacitorConfig = {
  appId: 'com.bjculver.climbing',
  appName: 'Climbing Training',
  webDir: 'dist',
  server: {
    // The app is served from https://localhost inside the WebView. Cognito's
    // hosted sign-in page loads in the same WebView (not the system browser),
    // so its redirect back to https://localhost/callback lands in the app.
    androidScheme: 'https',
    allowNavigation: ['climbing-app-dev-bjculver.auth.us-east-1.amazoncognito.com'],
  },
}

export default config
