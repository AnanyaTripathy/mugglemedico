import Link from "next/link"

const sections = [
  {
    title: "1. Information We Collect",
    content: (
      <>
        <p>
          <span className="font-semibold">Personal information:</span> Name,
          email address, and profile details (if account features are enabled).
        </p>
        <p>
          <span className="font-semibold">Device information:</span> Device type
          and model, operating system version, app version, language
          preferences, and crash logs.
        </p>
        <p>
          <span className="font-semibold">Usage information:</span> Gameplay
          progress, quiz scores and achievements, time spent in the app, and
          features used.
        </p>
      </>
    ),
  },
  {
    title: "2. How We Use Information",
    content: (
      <ul>
        <li>Provide and maintain the app.</li>
        <li>Improve educational content and gameplay.</li>
        <li>Save your progress and preferences.</li>
        <li>Analyze performance and fix bugs.</li>
        <li>Respond to support requests.</li>
      </ul>
    ),
  },
  {
    title: "3. Advertising & Analytics",
    content: (
      <>
        <p>
          We use third-party services to understand usage and show relevant ads.
          These services may collect data that identifies your device.
        </p>
        <ul className="text-blue-600 dark:text-blue-400">
          <li>
            <Link
              href="https://policies.google.com/privacy"
              target="_blank"
              rel="noopener noreferrer"
            >
              Google Play Services
            </Link>
          </li>
          <li>
            <Link
              href="https://firebase.google.com/support/privacy"
              target="_blank"
              rel="noopener noreferrer"
            >
              Firebase Analytics
            </Link>
          </li>
          <li>
            <Link
              href="https://policies.google.com/technologies/ads"
              target="_blank"
              rel="noopener noreferrer"
            >
              Google AdMob
            </Link>
          </li>
        </ul>
      </>
    ),
  },
  {
    title: "4. Data Sharing",
    content: (
      <p>
        <b>We do not sell your personal information.</b> We may share limited
        data with trusted service providers (such as analytics and advertising
        partners) that help us run the app, and we may disclose information when
        required by law.
      </p>
    ),
  },
  {
    title: "5. Data Security",
    content: (
      <p>
        We use reasonable measures to protect your information. However, no
        method of electronic transmission or storage is completely secure, so we
        cannot guarantee absolute security.
      </p>
    ),
  },
  {
    title: "6. Children's Privacy",
    content: (
      <p>
        MuggleMedico is an educational app for students and may be used by
        children. We do not knowingly collect personal information from children
        without appropriate consent where the law requires it. If you are a
        parent or guardian and believe your child has given us personal
        information, contact us and we will remove it.
      </p>
    ),
  },
  {
    title: "7. Your Rights",
    content: (
      <>
        <p>Depending on where you live, you may have the right to:</p>
        <ul>
          <li>Access the personal data we hold about you.</li>
          <li>Ask us to correct inaccurate data.</li>
          <li>Ask us to delete your data.</li>
          <li>Withdraw your consent where applicable.</li>
        </ul>
      </>
    ),
  },
  {
    title: "8. Third-Party Services",
    content: (
      <p>
        The app may link to or integrate with third-party services. We are not
        responsible for their privacy practices, so please review their
        policies.
      </p>
    ),
  },
  {
    title: "9. Changes to This Policy",
    content: (
      <p>
        We may update this policy from time to time. Changes will appear on this
        page with a new {`"Last updated"`} date.
      </p>
    ),
  },
  {
    title: "10. Contact Us",
    content: (
      <p>
        Questions about your privacy? Email us at{" "}
        <a
          href="mailto:privacy@mugglemedico.com"
          className="font-medium text-blue-600 underline underline-offset-4 dark:text-blue-400"
        >
          privacy@mugglemedico.com
        </a>
        . We aim to reply within 2–3 business days.
      </p>
    ),
  },
]

export default function PrivacyPolicyPage() {
  return (
    <main className="min-h-screen bg-white dark:bg-gray-950">
      <header className="bg-blue-50 px-5 py-16 text-center sm:py-20 dark:bg-gray-900">
        <div className="mx-auto flex max-w-3xl flex-col items-center gap-3">
          <p className="text-sm font-semibold tracking-wider text-blue-600 uppercase">
            MuggleMedico
          </p>

          <h1 className="text-3xl font-bold tracking-tight text-gray-900 capitalize sm:text-4xl dark:text-gray-100">
            Privacy Policy
          </h1>

          <p className="text-sm text-muted-foreground dark:text-gray-400">
            Last updated: May 24, 2026
          </p>
        </div>
      </header>
      <article className="mx-auto w-full max-w-3xl px-5 py-10 sm:px-8 sm:py-14">
        <div className="space-y-5 text-base leading-7 text-gray-600 sm:space-y-6 dark:text-gray-300">
          <p className="text-gray-700 dark:text-gray-300">
            This Privacy Policy explains how <b>Beyond BTech</b>{" "}
            {`("we", "us")`}
            collects, uses, and protects information when you use the{" "}
            <b>MuggleMedico</b> mobile app on the Google Play Store. By using
            the app, you agree to this policy.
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
