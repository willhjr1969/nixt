# Nixt for iPhone

Created by Willie Houston III.

`src/` is the app. `npm run sync` builds it into the Xcode project in `ios/`. `.github/workflows/nixt.yml` compiles, signs, uploads and submits it on GitHub's Apple computers, so no Mac is needed.

## Once, by hand (Apple only accepts these from the account owner)

1. Apple Developer Program membership active and the latest agreements accepted.
2. App Store Connect > Users and Access > Integrations > App Store Connect API: make a key with the **Admin** role (cloud signing needs it). Download the .p8 file. Apple lets you download it once.
3. This repository > Settings > Secrets and variables > Actions.
   - Secrets: `ASC_KEY_ID`, `ASC_ISSUER_ID`, `ASC_KEY_P8` (the whole text of the .p8 file), `REVIEW_PHONE` (with country code, such as +1...).
   - Variables: `SUPPORT_EMAIL`. Apple needs it to submit, and it appears on the public support and privacy pages. Until it is set, those pages link to this repository’s Issues instead.
4. This repository > Settings > Pages > Source: **GitHub Actions**.

Never paste the key into a chat, an email or a file in this repository.

## Then run the steps (Actions > Nixt > Run workflow)

1. `website` puts the support and privacy pages online.
2. `prepare` registers `com.williehouston.nixt`. It then stops and asks for the app record.
   In App Store Connect choose Apps, +, New App: iOS, name "Nixt: Subscription Tracker", English (U.S.), bundle ID com.williehouston.nixt, SKU nixt.
   In the new app set: Price (Free), App Privacy ("Data Not Collected"), Age Rating, and Content Rights.
3. `testflight` sends a build to your own iPhone. Try it there first.
4. `submit` uploads the build, listing and screenshots, then submits to App Review. After approval, press Release.

The bundle ID can't change after the first upload. To change it, replace `com.williehouston.nixt` everywhere before step 2.

For the next version, raise `VERSION` in `fastlane/Fastfile` and `MARKETING_VERSION` in the Xcode project.
