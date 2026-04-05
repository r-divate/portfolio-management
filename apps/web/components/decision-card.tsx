import type { DecisionCard as DecisionCardType } from "@/lib/types";

type Props = {
  card: DecisionCardType;
};

export function DecisionCard({ card }: Props) {
  return (
    <section className="wa-card p-4">
      <h3 className="text-lg font-medium">Decision Card</h3>
      <p className="mt-2 text-sm text-slate-300">
        Signal: <span className="font-semibold text-emerald-400">{card.decision}</span> ({Math.round(card.confidence * 100)}%)
      </p>
      <ul className="mt-3 space-y-2 text-sm text-slate-300 list-disc pl-4">
        {card.rationale.map((item) => (
          <li key={item}>{item}</li>
        ))}
      </ul>
      {card.optionsIdeas.length > 0 ? (
        <ul className="mt-3 space-y-2 text-sm text-slate-300 list-disc pl-4">
          {card.optionsIdeas.map((item) => (
            <li key={item}>{item}</li>
          ))}
        </ul>
      ) : null}
    </section>
  );
}
