const games = [
  {
    tag: "Immunology",
    title: "Immune Defence",
    note: "How T-cells identify pathogens",
    progress: "70%",
  },
  {
    tag: "Genetics",
    title: "DNA Replication Lab",
    note: "Build the replication fork",
    progress: "45%",
  },
  {
    tag: "Physiology",
    title: "Heart Pump Simulator",
    note: "Trace blood through the heart",
    progress: "25%",
  },
]

export function PhoneMockup() {
  return (
    <div className="relative z-[1] max-[900px]:hidden">
      <div className="relative mx-auto h-[440px] w-[220px] overflow-hidden rounded-[36px] border-8 border-[#1e293b] bg-[#0f172a] shadow-[0_30px_60px_rgba(0,0,0,0.4),0_0_0_1px_rgba(255,255,255,0.05)]">
        <div className="flex size-full flex-col items-center bg-[linear-gradient(180deg,#1e3a5f_0%,#0f172a_100%)] px-4 py-6">
          <div className="mb-4 text-[13px] font-bold text-[#60a5fa]">
            MuggleMedico
          </div>
          {games.map((game) => (
            <div
              key={game.title}
              className="mb-[10px] w-full rounded-[16px] border border-[rgba(255,255,255,0.1)] bg-[rgba(255,255,255,0.05)] p-[14px]"
            >
              <div className="mb-2 inline-block rounded-[4px] bg-[rgba(96,165,250,0.1)] px-[7px] py-[2px] text-[9px] text-[#60a5fa]">
                {game.tag}
              </div>
              <div className="mb-1 text-[11px] font-semibold text-[#e2e8f0]">
                {game.title}
              </div>
              <div className="mb-2 text-[9px] text-[#64748b]">{game.note}</div>
              <div className="h-1 overflow-hidden rounded-[2px] bg-[rgba(255,255,255,0.1)]">
                <div
                  className="h-full rounded-[2px] bg-[linear-gradient(90deg,#3b82f6,#60a5fa)]"
                  style={{ width: game.progress }}
                />
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  )
}
