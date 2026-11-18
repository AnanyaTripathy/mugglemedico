const sections = [
  {
    title: "1. Eligibility",
    content: (
      <p>
        You must be <b>13 years or older</b> to use MuggleMedico. By using the
        app, you confirm that you meet this requirement.
      </p>
    ),
  },
  {
    title: "2. Educational Purpose",
    content: (
      <p>
        MuggleMedico supports learning through interactive gameplay. Its content
        is for educational and informational purposes only and is not
        professional medical advice, diagnosis, or treatment.
      </p>
    ),
  },
  {
    title: "3. User Responsibilities",
    content: (
      <div>
        <p>You agree to:</p>
        <ul className="list-disc space-y-2! pl-6">
          <li>Use the app only for lawful purposes</li>
          <li>Not hack, disrupt, or damage the app</li>
          <li>Not misuse features, scores, rewards, or systems</li>
          <li>
            Not copy, distribute, or modify app content without permission
          </li>
        </ul>
        <p>Violations may result in suspension or termination of access.</p>
      </div>
    ),
  },
  {
    title: "4. Intellectual Property",
    content: (
      <p>
        All content in MuggleMedico, including logos, design, graphics,
        educational content, game mechanics, text, audio, and animations,
        belongs to Beyond BTech and is protected by law. Unauthorized use,
        reproduction, or distribution is prohibited.
      </p>
    ),
  },
  {
    title: "5. In-App Purchases & Ads",
    content: (
      <p>
        The app may show advertisements and offer optional in-app purchases.
        Purchases are processed through the Google Play Store and follow
        {`Google's`} payment policies. We are not responsible for issues with
        third-party payment providers or advertisers.
      </p>
    ),
  },
  {
    title: "6. Privacy",
    content: (
      <p>
        Your use of the app is also governed by our Privacy Policy. We collect
        limited information, such as device information, gameplay progress,
        crash analytics, and performance data, to improve the {`app's`}
        functionality, experience, and security.
      </p>
    ),
  },
  {
    title: "7. Third-Party Services",
    content: (
      <p>
        The app may use third-party services such as analytics providers, cloud
        services, and ad networks. They process data under their own privacy
        policies and terms.
      </p>
    ),
  },
  {
    title: "8. Disclaimer",
    content: (
      <p>
        The app is provided <b>{`"as is"`}</b> and <b>{`"as available"`}</b>. We
        do not guarantee that it will always be available or error-free, or that
        it will produce any particular educational result. You use the app at
        your own risk.
      </p>
    ),
  },
  {
    title: "9. Limitation of Liability",
    content: (
      <p>
        To the maximum extent permitted by law, <b>Beyond BTech</b> is not
        liable for indirect damages, data loss, service interruption, loss of
        progress, or device issues arising from your use of the app.
      </p>
    ),
  },
  {
    title: "10. Termination",
    content: (
      <p>
        We may suspend or end your access at any time for violations of these
        Terms or misuse of the app. You may stop using and uninstall the app at
        any time.
      </p>
    ),
  },
  {
    title: "11. Changes to These Terms",
    content: (
      <p>
        We may update these Terms from time to time. Updates will be posted in
        the app or on the Google Play listing. Continued use after an update
        means you accept the revised Terms.
      </p>
    ),
  },
  {
    title: "12. Governing Law",
    content: (
      <p>
        These Terms are governed by the <b>laws of India</b>.
      </p>
    ),
  },
  {
    title: "13. Google Play Compliance",
    content: (
      <p>
        You must also follow all applicable Google Play Store policies while
        using the app.
      </p>
    ),
  },
  {
    title: "14. Contact",
    content: (
      <div>
        <p>
          <b>Developer</b>: Beyond BTech
        </p>
        <p>
          <b>App</b>: MuggleMedico
        </p>
        <p>
          <b>Email</b>:{" "}
          <a
            href="mailto:support@mugglemmedico.com"
            className="font-medium text-blue-600 underline underline-offset-4"
          >
            support@mugglemmedico.com
          </a>
        </p>
        <p>
          <b>Address</b>: Bhubaneswar, Odisha, India
        </p>
      </div>
    ),
  },
]

export default function TermsAndConditionsPage() {
  return (
    <main className="min-h-screen bg-white dark:bg-gray-950">
      <header className="bg-blue-50 px-5 py-16 text-center sm:py-20 dark:bg-gray-900">
        <div className="mx-auto flex max-w-3xl flex-col items-center gap-3">
          <p className="text-sm font-semibold tracking-wider text-blue-600 uppercase">
            MuggleMedico
          </p>

          <h1 className="text-3xl font-bold tracking-tight text-gray-900 capitalize sm:text-4xl dark:text-gray-100">
            Terms & Conditions
          </h1>

          <p className="text-sm text-muted-foreground dark:text-gray-400">
            Last updated: May 24, 2026
          </p>
        </div>
      </header>
      <article className="mx-auto w-full max-w-3xl px-5 py-10 sm:px-8 sm:py-14">
        <div className="space-y-5 text-base leading-7 text-gray-600 sm:space-y-6 dark:text-gray-300">
          <p className="text-gray-700 dark:text-gray-300">
            Welcome to <b>MuggleMedico</b>, an educational gaming app operated
            by <b>Beyond BTech</b>. These Terms apply to your use of the app on
            the Google Play Store. By downloading, installing, or using the app,
            you agree to these Terms. If you do not agree, please do not use the
            app.
          </p>
          {sections.map((section) => (
            <section key={section.title} className="space-y-3">
              <h2 className="text-lg leading-7 font-bold text-blue-700 dark:text-blue-400">
                {section.title}
              </h2>

              <div className="space-y-3 [&_a]:font-medium [&_a]:underline [&_a]:decoration-blue-300 [&_a]:underline-offset-4 [&_a:hover]:text-blue-700 dark:[&_a:hover]:text-blue-300 [&_li]:pl-1 [&_p]:leading-7 [&_ul]:list-disc [&_ul]:space-y-2 [&_ul]:pl-6">
                {section.content}
              </div>
            </section>
          ))}
        </div>
      </article>
    </main>
  )
}
