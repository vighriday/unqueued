import { describe, expect, it } from 'vitest';
import { deriveProjectTitle, employerFrom, extractProposalsFromPages, KNOWN_SKILLS } from '../services/factExtractor';

const extract = (text: string) => extractProposalsFromPages([{ page: 1, text }], 'paste');
const labelsOf = (text: string, kind: string) => extract(text).filter((p) => p.kind === kind).map((p) => p.label);

describe('fact extractor', () => {
  it('matches hyphenated skills but not short tokens inside phrases', () => {
    expect(labelsOf('Shipped a PostgreSQL-backed ledger and Kafka-based ingestion.', 'skill')).toEqual(
      expect.arrayContaining(['PostgreSQL', 'Kafka']),
    );
    const noisy = labelsOf('The go-to person to go live on Go-to-market launches.', 'skill');
    expect(noisy).not.toContain('Go');
    expect(labelsOf('Services written in Go and SQL.', 'skill')).toEqual(expect.arrayContaining(['Go', 'SQL']));
  });

  it('proposes past employers from "role at Company" and skips institutions', () => {
    const text = [
      'Backend Intern at Razorpay, Bengaluru (May 2024 - Jul 2024)',
      'Software Engineer at Google Cloud Platform team',
      'Research Intern at IIT Bombay',
      'Engineering at scale for payments',
    ].join('\n');
    expect(labelsOf(text, 'employer')).toEqual(['Razorpay', 'Google Cloud Platform']);
    expect(labelsOf(text, 'institution')).toEqual(['IIT Bombay']);
  });

  it('derives readable project titles instead of cutting mid-word', () => {
    expect(deriveProjectTitle('Ledger Lens: Built a reconciliation service in Python')).toBe('Ledger Lens');
    expect(deriveProjectTitle('Ledger Lens (FastAPI, Postgres) - Built a reconciliation API')).toBe('Ledger Lens');
    expect(deriveProjectTitle('Built a distributed reconciliation service reducing tail latency by 35%.')).toBe(
      'Distributed reconciliation service',
    );
    const [project] = extract('Ledger Lens: Built a reconciliation service in Python for 2M rows a day').filter(
      (p) => p.kind === 'project',
    );
    expect(project.label).toBe('Ledger Lens');
    expect(project.detail).toBe('Built a reconciliation service in Python for 2M rows a day');
  });

  it('never lets a skill-heavy CV crowd out projects', () => {
    const text = `Skills: ${KNOWN_SKILLS.join(', ')}\nBuilt a voice agent pipeline with WebRTC streaming for clinics.`;
    const proposals = extract(text);
    expect(proposals.some((p) => p.kind === 'project')).toBe(true);
    expect(proposals.filter((p) => p.kind === 'skill').length).toBeLessThanOrEqual(40);
    expect(proposals.some((p) => p.kind === 'project' && p.label.startsWith('Skills'))).toBe(false);
  });

  it('reads employers from "Company — Role" header lines but not the CV name line', () => {
    const text = [
      'Riya Sharma - Software Engineer',
      'Experience',
      'Razorpay — Backend Intern (May 2024 – Aug 2024)',
      'Software Engineering Intern | Freshworks',
      'Zoho, Chennai - SDE Intern',
      'IIT Bombay — Research Intern',
      'Ledger Lens - Built a reconciliation API for engineers',
    ].join('\n');
    expect(labelsOf(text, 'employer')).toEqual(['Razorpay', 'Freshworks', 'Zoho']);
  });

  it('reads any skill from the CV skills section, not only known ones', () => {
    const text = [
      'TECHNICAL SKILLS',
      'Languages: Kotlin, Swift, Dart (Advanced), English, Hindi',
      'Frameworks | Flutter • Spring Boot • Jetpack Compose',
      'Tools: Figma, Postman and Jira, CI/CD',
      'Interests: fintech, climate',
      'PROJECTS',
      'Rider App: Built a ride-sharing app using Flutter, Firebase and Google Maps API to cut wait times.',
      'Payments sync - Engineered a ledger with Kafka for 2M rows a day.',
    ].join('\n');
    const skills = labelsOf(text, 'skill');
    expect(skills).toEqual(
      expect.arrayContaining(['Kotlin', 'Swift', 'Dart', 'Flutter', 'Spring Boot', 'Jetpack Compose', 'Figma', 'Postman', 'Jira', 'CI/CD', 'Firebase', 'Google Maps API', 'Kafka']),
    );
    for (const noise of ['Advanced', 'English', 'Hindi', 'fintech', 'climate', 'PROJECTS', 'Rider App']) expect(skills).not.toContain(noise);
    expect(skills.filter((s) => s.toLowerCase() === 'flutter')).toHaveLength(1);
  });

  it('stops "using" lists at the first plain-prose word', () => {
    expect(labelsOf('Built a cache using Redis to cut latency for checkout.', 'skill')).toEqual(['Redis']);
    expect(labelsOf('Designed dashboards using simple charts for ops.', 'skill')).toEqual([]);
  });

  it('reads only the leading capitalised words of an employer', () => {
    expect(employerFrom('the Zoho Corporation in Chennai')).toBe('Zoho Corporation');
    expect(employerFrom('Swiggy May 2023')).toBe('Swiggy');
    expect(employerFrom('scale')).toBe('');
  });
});
